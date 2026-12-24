"""Pinned Industrial LTL archive. No synthetic edges, even at dead ends."""
import collections as c, csv, ctypes as ct, hashlib, json, re, subprocess as sp, sys
from pathlib import Path
import gzip

def sha(b):
    return hashlib.sha256(b).hexdigest()

def compact(x):
    return json.dumps(x,ensure_ascii=False,separators=(',',':'))

def save(p,x):
    p=Path(p)
    p.parent.mkdir(exist_ok=True,parents=True)
    p.write_text(compact(x)+'\n')

def table(path,keys,rows):
    path=Path(path)
    path.parent.mkdir(exist_ok=True,parents=True)
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=keys,lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def header(name):
    return (Path(__file__).resolve().parents[1]/'protocol/templates'/(name+'.csv')).read_text(encoding='utf-8-sig').strip().split(',')

class Model:
    def __init__(self,name,variant='arithmetic'):
        self.name=name
        self.d=Path('r')/variant/name
        self.file=lambda pattern:next(self.d.glob(pattern))
        self.props=self.file('*properties.txt').read_text().splitlines()
        self.letters=[l.split('[')[1].split(']')[0].split(', ') for l in self.props[:2]]
        self.ins,self.outs=self.letters
        self.codes={s:int(v) for s,v in map(str.split,self.file('*mapping*').read_text().splitlines())}
        self.inputs=[self.codes[i] for i in self.ins]
        self.aps=['i'+x for x in self.ins]+['o'+x for x in self.outs]
        assert len(set(self.codes.values()))==len(self.codes) and all(x in self.codes for x in self.ins+self.outs)
        src=self.file('*.c').open().read(16384)
        self.c_inputs=list(map(int,re.search(r'inputs\[\] = \{(.*?)\}',src)[1].split(',')))
        j=self.file('*.java').open().read(16384)
        names=re.findall(r'"(.*?)"',re.search(r'inputs = \{(.*?)\}',j)[1])
        assert sorted(names)==sorted(self.ins)
        self.mapping_ok=sorted(self.inputs)==sorted(self.c_inputs)
        assert self.mapping_ok or (name,variant)==('m34','data-structures')
        h,*ls=self.file('*.aut').read_text().splitlines()
        self.start,self.de,self.n=map(int,re.fullmatch(r'des \((\d+),(\d+),(\d+)\)',h).groups())
        assert 0<=self.start<self.n
        self.edges=[];self.go={};self.out=c.defaultdict(list)
        for l in ls:
            a,i,o,b=re.fullmatch(r'\((\d+),"(.+) / (.+)",(\d+)\)',l).groups()
            a,b=int(a),int(b)
            assert i in self.ins and o in self.outs and (a,i) not in self.go
            assert 0<=min(a,b)<=max(a,b)<self.n
            e=len(self.edges)
            self.go[a,i]=e; self.out[a].append(e); self.edges.append((a,'i'+i,'o'+o,b))
        self.access=self.bfs(self.start)
        self.loops={}
        for a in self.access:
            self.loops[a]=self.bfs(a,cycle=True)
        self.close={}
        for a in self.access:
            if self.loops[a]: self.close[a]=([],self.loops[a])
            else:
                z=next(((p,self.loops[q]) for q,p in self.bfs(a).items() if self.loops[q]),None)
                if z:self.close[a]=z
        if name=='m217':
            assert (self.n,len(self.access),self.de,len(ls),set(range(self.n))-set(self.access))==(14,13,2226,32,{2})
            assert sha(self.file('*.aut').read_bytes())=='e729649d19b6e6118c81b5881804132b70abbad3e6f642016577fd12f5c3aba0'

    def bfs(self,a,cycle=False):
        paths={a:[]}; queue=[a]
        for q in queue:
            for e in self.out[q]:
                b=self.edges[e][3]
                if cycle and b==a:return paths[q]+[e]
                if b not in paths:
                    paths[b]=paths[q]+[e];queue.append(b)
        return None if cycle else paths

    def walk(self,path,j):
        states=[self.start]; events=[]
        assert 0<=j<len(path)
        for e in path:
            a,i,o,b=self.edges[e]
            assert states[-1]==a
            states.append(b);events.extend((i,o))
        assert states[-1]==states[j]
        for k in range(j,len(path)):
            assert self.edges[path[k]]==(states[k],events[2*k],events[2*k+1],states[k+1])
        return states,events

    def logs(self):
        with self.file('*.traces').open() as f:
            total,n=map(int,next(f).split())
            symbols=set()
            for line,s in enumerate(f,2):
                lab,h,*ev=s.split()
                assert lab=='1' and int(h)==len(ev) and not len(ev)%2
                symbols.update(ev)
                q=self.start;path=[]
                for i,o in zip(ev[::2],ev[1::2]):
                    e=self.go[q,i]
                    assert self.edges[e][2]=='o'+o
                    path.append(e);q=self.edges[e][3]
                conn,cy=self.close.get(q,([],[]))
                if cy:self.walk(path+conn+cy,len(path)+len(conn))
                yield line,path,conn,cy
            assert line==total+1
            self.log_symbols=(n,len(symbols))

def program(k,dest,limit):
    """The arithmetic C99 versions have scalar globals only. Include even stale variables."""
    src=k.file('*.c').read_text()
    decl=src.split('void calculate_outputm1(int input)')[0]
    names=re.findall(r'\bint\s+(a\d+|cf)\s*=',decl)
    assert set(names)==set(re.findall(r'\ba\d+\b',src))|{'cf'}
    assert not re.search(r'\b(?:static|long|float|double|char|short|union|struct)\b',src)
    assert set(re.findall(r'\bint\s+(\w+)',src))==set(names)|{'input','inputs','main'}
    assert len(re.findall(r'printf\("%d\\n", \d+\); fflush\(stdout\);',src))==len(k.edges)
    # Interpose only the I/O. Rejection, control and updates are executed by the compiled program.
    code='''#include <stdio.h>
#include <assert.h>
static int result;
#define printf(fmt,n) (assert(!result),result=(n))
#define fprintf(s,fmt,n) (assert(!result),result=-1)
#define fflush(f) ((void)0)
#define main original_main
#include "'''+str(k.file('*.c').resolve())+'''"
#undef main
static int *ptrs[]={'''+','.join('&'+a for a in names)+'''};
#define N (sizeof ptrs/sizeof *ptrs)
void readstate(int *dst){for(int i=0;i<N;i++) dst[i]=*ptrs[i];}
void restore(int *src){for(int i=0;i<N;i++) *ptrs[i]=src[i];}
int step(int x){result=0;calculate_output(x);assert(result && ((result<0)==cf));return result;}
'''
    tmp=dest/'step.c'; tmp.write_text(code)
    lib=dest/'system.so'
    sp.run(['gcc','-std=c99','-O0','-fPIC','-shared','-fno-strict-overflow','-o',lib,tmp],check=True)
    dll=ct.CDLL(str(lib.resolve())); reg=(ct.c_int*len(names))()
    dll.readstate(reg); start=bytes(reg)
    def step(state,x):
        dll.restore(state)
        y=dll.step(x)
        if y==-1:return None,None
        dll.readstate(reg)
        return y,bytes(reg)
    known={(k.start,start):0}; queue=[(k.start,start)]; parents=[None]
    legal=0;closed=0; seen=set()
    def prefix(t):
        path=[]
        while parents[t]:
            t,x=parents[t];path.append(x)
        return path[::-1]
    mismatch=None
    with gzip.open(dest/'relation.jsonl.gz','wt') as rel:
        for t,(q,state) in enumerate(queue):
            if t>=limit:break
            delta=[]
            for i,x in zip(k.ins,k.inputs):
                y,nxt=step(state,x)
                e=k.go.get((q,i))
                if (e is None)!=(y is None) or e is not None and k.codes[k.edges[e][2][1:]]!=y:
                    mismatch=dict(prefix=prefix(t)+[x],state=q,output=y,edge=e)
                    break
                if e is None:continue
                legal+=1;seen.add(e)
                pair=k.edges[e][3],nxt
                if pair not in known:
                    known[pair]=len(queue);queue.append(pair);parents.append((t,x))
                delta.append([e,known[pair]])
            if mismatch:break
            rel.write(compact([q,list(type(reg).from_buffer_copy(state)),delta])+'\n')
            closed+=1
    # Direct source replay also covers logs and reference states beyond any open frontier.
    count=steps=0; failed_access=[];failed_logs=[]
    for path in list(k.access.values())+[k.access[a]+[e] for e,(a,_,_,_) in enumerate(k.edges) if a in k.access]:
        dll.restore(start)
        for u,e in enumerate(path):
            a,i,o,b=k.edges[e];y=dll.step(k.codes[i[1:]])
            if y!=k.codes[o[1:]]:
                failed_access.append([path[:u+1],y]);break
    with gzip.open(dest/'logs.jsonl.gz','wt') as f:
        for no,path,con,cy in k.logs():
            dll.restore(start)
            for u,e in enumerate(path+con+cy+cy):
                a,i,o,b=k.edges[e];y=dll.step(k.codes[i[1:]])
                if y!=k.codes[o[1:]]:
                    failed_logs.append([no,u,len(path),y]);break
            count+=1;steps+=len(path)
            f.write(compact([no,path,con,cy])+'\n')
    save(dest/'differences.json',dict(access=failed_access,logs=failed_logs))
    return dict(bad_access=len(failed_access),bad_original_logs=sum(j<n for _,j,n,_ in failed_logs),bad_extended_logs=len(failed_logs),pairs=len(queue),processed=closed,tested_inputs=closed*len(k.ins),legal=legal,
                remaining_frontier=len(queue)-closed,seen_edges=len(seen),mismatch=mismatch,
                logs=count,log_steps=steps,symbols=k.log_symbols,state_width=len(names),variables=names,
                states=len(k.access),listed=len(k.edges),access=k.access,unreachable=sorted(set(range(k.n))-set(k.access)))

if __name__=='__main__':
    for name in sys.argv[1:] or ['m217','m34','m85']:
        dest=Path('audit')/name;dest.mkdir(exist_ok=True,parents=True)
        k=Model(name);alt=Model(name,'data-structures')
        assert (k.aps,k.edges,k.start,k.props)==(alt.aps,alt.edges,alt.start,alt.props)
        for pat in ('*.traces','*.csv','*.aut'):
            assert k.file(pat).read_bytes()==alt.file(pat).read_bytes()
        rec=program(k,dest,{'m217':500000,'m34':500000,'m85':150000}[name])
        save(dest/'coverage.json',rec)
        print(name,{a:v for a,v in rec.items() if a not in ['variables','access','unreachable']},flush=True)
