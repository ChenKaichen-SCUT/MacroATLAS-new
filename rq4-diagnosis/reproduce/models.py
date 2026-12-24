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
        assert len(self.edges)==len(ls) and set(self.close)<=set(self.access)
        # Mutual reachability defines SCCs. Include noncyclic singleton components.
        self.components=[]
        pending=set(self.access)
        while pending:
            a=min(pending)
            group=[q for q in self.bfs(a) if a in self.bfs(q)]
            self.components.append(sorted(group))
            pending.difference_update(group)
        cyclic={q for part in self.components for q in part if len(part)>1 or self.loops[q]}
        assert set(self.close)=={q for q in self.access if cyclic.intersection(self.bfs(q))}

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


def components():return sorted(p.name for p in Path('r/arithmetic').iterdir() if p.is_dir())
