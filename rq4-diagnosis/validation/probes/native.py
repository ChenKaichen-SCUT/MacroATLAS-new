from pathlib import Path
import subprocess as sp,ctypes as ct,re,json,sys,shutil,hashlib
from collections import defaultdict,deque,Counter
import gzip,csv

limits=json.load(open("model-budget.json"))
def sha(b):return hashlib.sha256(b).hexdigest()
def save(p,z):p.parent.mkdir(exist_ok=True,parents=True);p.write_text(json.dumps(z,separators=(',',':'))+'\n')
def load(p):return json.loads(p.read_bytes())
def state_id(v):return sha(v.encode())
def category(expected,actual):
    if actual in ("SILENT","STDERR","EXCEPTION") or "|" in actual:return actual.split('|')[0] if '|' not in actual else "MULTIPLE"
    if expected is None:return "BOTH_REJECT" if actual=="REJECT" else "EXTRA"
    if actual=="REJECT":return "REJECT"
    return "OK" if actual==expected else "WRONG"

class Source:
    def __init__(self,d):
        self.dir=d
        self.name=d.name;self.variant=d.parent.name
        self.file=lambda suffix:next(d.glob('*'+suffix))
        self.raw={f.name:sha(f.read_bytes()) for f in d.iterdir() if f.is_file()}
        self.props=self.file("properties.txt").read_text().splitlines()
        self.inputs,self.outputs=[x[x.index('[')+1:x.index(']')].split(', ') for x in self.props[:2]]
        mapping=[row.split() for row in self.file('mapping*').read_text().splitlines()]
        self.code={k:int(v) for k,v in mapping}
        self.rev={int(v):k for k,v in mapping}
        assert len(self.code)==len(mapping)==len(self.rev)
        c=self.file('.c').open().read(16384);j=self.file('.java').open().read(16384)
        self.declared=list(map(int,re.search(r'inputs\[\]\s*=\s*\{([^}]+)',c)[1].split(',')))
        self.letters=re.findall(r'"([^"]+)"',re.search(r'inputs\s*=\s*\{([^}]+)',j)[1])
        self.ready={'C':sorted(self.declared)==sorted(self.code[x] for x in self.inputs),
                    'Java':sorted(self.letters)==sorted(self.inputs)}
        h,*body=self.file('.aut').read_text().splitlines()
        self.init,self.count,self.size=map(int,re.findall('[0-9]+',h))
        self.steps=[];self.out=defaultdict(dict)
        for e,row in enumerate(body):
            u,pair,v=row[1:-1].split(',');i,o=pair.strip('"').split(' / ')
            u,v=int(u),int(v)
            assert i in self.inputs and o in self.outputs and i not in self.out[u] and 0<=min(u,v)<=max(u,v)<self.size
            self.steps.append((u,i,o,v));self.out[u][i]=e
        self.paths=self.bfs(self.init)
        self.cycles={}
        for u in self.paths:
            z=self.bfs(u,True)
            if z:self.cycles[u]=z
        self.suffix={}
        for u in self.paths:
            self.suffix[u]=next(((p,self.cycles[v]) for v,p in self.bfs(u).items() if v in self.cycles),None)
    def bfs(self,s,loop=False):
        seen={s:[]};todo=[s]
        for u in todo:
            for e in self.out[u].values():
                v=self.steps[e][3]
                if loop and v==s:return seen[u]+[e]
                if v not in seen:seen[v]=seen[u]+[e];todo.append(v)
        return None if loop else seen
    def symbols(self,path):return [self.steps[e][1] for e in path]
    def paths_to_test(self):
        for i,(u,_,_,_) in enumerate(self.steps):
            if u in self.paths:yield 'edge',i,self.paths[u]+[i],0
        with self.file('.traces').open() as f:
            total=int(next(f).split()[0])
            for n,line in enumerate(f,2):
                tag,count,*ev=line.split()
                assert tag=='1' and int(count)==len(ev) and len(ev)%2==0
                path=[];u=self.init
                for i,o in zip(ev[::2],ev[1::2]):
                    e=self.out[u][i]
                    assert self.steps[e][2]==o
                    path.append(e);u=self.steps[e][3]
                conn,cy=self.suffix[u] or ([],[])
                yield 'log',n,path+conn+cy+cy,len(path)
            assert n==total+1

class C:
    def __init__(self,k,d):
        self.k=k
        f=k.file('.c');src=f.read_text()
        assert not re.search(r'\b(static|long|float|double|char|short|struct|union)\b',src)
        items=re.findall(r'\bint\s+(\*?)\s*(a\d+|cf|inputs)(\[\])?\s*=',src)
        assert set(x for _,x,_ in items)==set(re.findall(r'\ba\d+\b',src))|{'cf','inputs'}
        assert set(re.findall(r'\bint\s+\*?\s*(\w+)',src))=={x for _,x,_ in items}|{'input','main'}
        assert not re.search(r'(a\d+|inputs)\[[^]]+\]\s*=(?!=)',src)
        arrays=[a for _,a,z in items if z]
        scalars=[a for ptr,a,z in items if not z and not ptr]
        pointers=[a for ptr,a,_ in items if ptr]
        self.fields=scalars+pointers
        self.immutable=arrays
        code='''#include <stdio.h>
#include <assert.h>
static int result;
#define printf(fmt,n) (assert(!result),result=(n))
#define fprintf(s,fmt,n) (assert(!result),result=-1)
#define fflush(f) ((void)0)
#define main archived_main
#include "'''+str(f.resolve())+'''"
#undef main
static int *values[]={'''+','.join('&'+a for a in scalars)+'''};
static int **refs[]={'''+','.join('&'+a for a in pointers)+'''};
static int *arrays[]={'''+','.join(arrays)+'''};
#define N (sizeof values/sizeof *values)
#define M (sizeof refs/sizeof *refs)
void freeze(int *p){
 for(int i=0;i<N;i++)p[i]=*values[i];
 for(int i=0;i<M;i++){int j=0;while(j<sizeof arrays/sizeof *arrays && arrays[j]!=*refs[i])j++;
 assert(j<sizeof arrays/sizeof *arrays);p[N+i]=j;}
}
void reset(int *p){for(int i=0;i<N;i++)*values[i]=p[i];for(int i=0;i<M;i++)*refs[i]=arrays[p[N+i]];}
int next_symbol(int x){result=0;calculate_output(x);return result;}
'''
        (d/'adapter.c').write_text(code)
        lib=d/'step.so'
        if not lib.exists():
            sp.run(['gcc','-O0','-std=c99','-fPIC','-shared',d/'adapter.c','-o',lib],check=True)
            sp.run(['gcc','-O0','-std=c99',f,'-o',d/'raw'],check=True)
        self.lib=ct.CDLL(str(lib.resolve()));self.reg=ct.c_int*len(self.fields)
        self.initial=self.reg();self.lib.freeze(self.initial)
        self.start=self.snap()
    def snap(self):
        vals=self.reg();self.lib.freeze(vals)
        return ','.join(map(str,vals))
    def run(self,word,with_state=False):
        self.lib.reset(self.initial)
        values=[]
        for i in word:
            y=self.lib.next_symbol(self.k.code[i])
            values.append('REJECT' if y==-1 else 'SILENT' if y==0 else self.k.rev.get(y,'?'+str(y)))
            if y==-1:break
        return values,self.snap() if with_state and values[-1]!='REJECT' else None
    def close(self):pass

class Java:
    def __init__(self,k,d):
        self.cls=re.findall(r'public class (\w+)',k.file('.java').open().read(300))[0]
        f=d/(self.cls+'.java')
        shutil.copyfile(k.file('.java'),f)
        target=d/(self.cls+'.class')
        if not target.exists():
            sp.run(['javac','-J-Xmx6g','-d',d,f],check=True)
        sp.run(['javac','-d',d,'Bridge.java'],check=True)
        self.cmd=['java','-Xmx2g','-cp',str(d),'Bridge',self.cls]
        self.proc=sp.Popen(self.cmd,stdin=sp.PIPE,stdout=sp.PIPE,text=True,bufsize=1)
        self.fields=self.proc.stdout.readline().strip().split(',')
        self.start=self.proc.stdout.readline().strip()
        assert len(self.fields)==len(self.start.split(','))
    def run(self,word,with_state=False):
        self.proc.stdin.write(('T ' if with_state else 'W ')+' '.join(word)+'\n')
        line=self.proc.stdout.readline()
        assert line
        a,*b=line.rstrip('\n').split('\t')
        return a.split(),b[0] if b else None
    def close(self):
        self.proc.stdin.close();assert not self.proc.wait()

def explore(k,d,lang,tool):
    width=len(k.inputs)
    todo=[(k.init,tool.start,[])]
    known={(k.init,tool.start):0}
    seen=set();bad=[];c=Counter();split=defaultdict(list)
    limit=limits['pairs_per_language_variant']
    with gzip.open(d/'relation.jsonl.gz','wt') as f:
        for num,(u,state,path) in enumerate(todo):
            if num>=limit:break
            options=[];prefix=k.symbols(path)
            for x in k.inputs:
                e=k.out[u].get(x)
                expected=k.steps[e][2] if e is not None else None
                ys,after=tool.run(prefix+[x],True)
                assert len(ys)==len(prefix)+1
                y=ys[-1]
                label=category(expected,y);c[label]+=1
                child=None
                if label=='OK':
                    v=k.steps[e][3]
                    seen.add(e);assert after
                    key=(v,after)
                    if key not in known:
                        known[key]=len(todo);todo.append((v,after,path+[e]))
                    child=known[key]
                elif label!='BOTH_REJECT':
                    bad.append(dict(pair=num,prefix=path,state=u,input=x,edge=e,expected=expected,actual=y,category=label,
                                live=k.steps[e][3] in k.suffix and bool(k.suffix[k.steps[e][3]]) if e!=None else None))
                options.append([e,y,child])
            split[u].append((num,[x[1] for x in options]))
            f.write(json.dumps([u,state,path,options],separators=(',',':'))+'\n')
    closed=min(limit,len(todo))
    save(d/'frontier.json',todo[closed:])
    save(d/'differences.json',bad)
    divided={q:dict(histories=len(v),outputs=len({tuple(y) for _,y in v})) for q,v in split.items() if len(v)>1}
    missed=sorted(set(i for i,x in enumerate(k.steps) if x[0] in k.paths)-seen)
    # Recompute each explicit access and each log from reset, including extensions.
    acc=Counter();first=[]
    with gzip.open(d/'paths.jsonl.gz','wt') as f:
        for kind,i,z,length in k.paths_to_test():
            values,_=tool.run(k.symbols(z))
            j=next((n for n,e in enumerate(z) if n>=len(values) or values[n]!=k.steps[e][2]),None)
            acc[kind]+=1
            if j!=None:
                acc['bad_'+kind]+=1
                if kind=='log' and j<length:acc['original']+=1
                first.append([kind,i,j,z[j],values[j] if j<len(values) else "SHORT",length])
            f.write(json.dumps([kind,i,z,length,j,values],separators=(',',':'))+'\n')
    save(d/'first.json',first)
    return dict(start=state_id(tool.start),variables=tool.fields,arrays=getattr(tool,'immutable',[]),reached=len(todo),processed=closed,
            frontier=len(todo)-closed,inputs=width,transitions=closed*width,observations=c,split=divided,matchedEdges=len(seen),
            missing=missed,first=bad[:1],paths=acc,divergences=len(bad),relation=sha(gzip.decompress((d/'relation.jsonl.gz').read_bytes())))

def build():
    for m in sorted(Path('r/arithmetic').iterdir()):
        for variant in sorted(Path("r").iterdir()):
            k=Source(variant/m.name)
            base=Path('systems')/m.name/k.variant
            save(base/'metadata.json',dict(hashes=k.raw,inputs=k.inputs,outputs=k.outputs,codes=k.code,declared=k.declared,java=k.letters,
                 mapping=k.ready,states=k.size,declaredTransitions=k.count,listed=len(k.steps),reachable=len(k.paths),initial=k.init))
            for lang,B,suffix in [('C',C,'.c'),('Java',Java,'.java')]:
                d=base/lang;d.mkdir(exist_ok=True)
                if not k.ready[lang] or k.file(suffix).stat().st_size>limits['source_bytes_per_native_compilation']:
                    save(d/'status.json',dict(incomplete="mapping" if not k.ready[lang] else "source capacity",frontier=[k.init]))
                    continue
                if (d/'status.json').exists():continue
                print(k.name,k.variant,lang,flush=True)
                tool=B(k,d)
                try:r=explore(k,d,lang,tool)
                finally:tool.close()
                save(d/'status.json',r)
                print({a:r[a] for a in ('processed','frontier','divergences','paths','first')},flush=True)
if __name__=='__main__':build()
