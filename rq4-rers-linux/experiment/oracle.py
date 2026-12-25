"""Independent source reader and decision code. No generation or learner imports."""
from pathlib import Path
from functools import lru_cache
import re, json, hashlib, csv, collections, time, itertools
import buddy, spot
def frozen(x):return tuple(map(frozen,x)) if isinstance(x,(list,tuple)) else x
def text(f):return f if isinstance(f,str) else f[0]+'('+','.join(map(text,f[1:]))+')'
def leaves(f):
    if isinstance(f,str):return {f}-{'TRUE','FALSE','?1'}
    return set().union(*(leaves(v) for v in f[1:]))
def locations(f,path=''):
    yield path,f
    if type(f)!=str:
        for i,g in enumerate(f[1:]):yield from locations(g,path+'LR'[i])
def replace(f,m):
    if type(f)==str:return m.get(f,f)
    return (f[0],*(replace(g,m) for g in f[1:]))
def infix(f):
    if type(f)==str:return {'TRUE':'1','FALSE':'0'}.get(f,json.dumps(f))
    if len(f)==2:return f[0]+'('+infix(f[1])+')'
    return '('+infix(f[1])+' '+('R' if f[0]=='V' else f[0])+' '+infix(f[2])+')'
def parsefun(s):
    toks=re.findall(r'[io]:\w+|\?1|->|\w+|[!|&(),]',s)
    assert ''.join(toks)==s
    stack=[]
    for t in toks:
        if t==')':
            i=len(stack)-1
            while stack[i]!='(':i-=1
            op=stack[i-1];args=stack[i+1:]
            assert len(args)==(1 if op in ['F','X','G','!'] else 3)
            if len(args)>1:assert args[1]==',' and op in ('U','V','->','|','&')
            stack[i-1:]=[(op,*args[::2])]
        else:stack.append(t)
    f,=stack
    assert text(f)==s
    return f
def eval_at(f,v,j,index=0):
    """Each entry of v is a set of atom names. Enumerate the exact orbit."""
    n=len(v)
    assert 0<=j<n
    @lru_cache(None)
    def rec(f,k):
        if type(f)==str:return f=='TRUE' or f!='FALSE' and f in v[k]
        o,x=f[:2]
        if o=='!':return not rec(x,k)
        if o=='X':return rec(x,(k+1 if k+1<n else j))
        if o=='&':return rec(x,k) and rec(f[2],k)
        if o=='|':return rec(x,k) or rec(f[2],k)
        if o=='->':return not rec(x,k) or rec(f[2],k)
        assert o in ('G','F','U','V')
        for u in itertools.chain(range(k,n),range(j,k)):
            if o=='G' and not rec(x,u):return False
            if o=='F' and rec(x,u):return True
            if o=='U':
                if rec(f[2],u):return True
                if not rec(x,u):return False
            if o=='V':
                if not rec(f[2],u):return False
                if rec(x,u):return True
        return o in ('G','V')
    ans=rec(f,index);rec.cache_clear()
    return ans
def cube(variables,s):
    c=buddy.bddtrue
    for a,b in variables.items():c&=b if a in s else -b
    return c
def word_test(a,names,vs,j):
    w=spot.make_twa_graph(a.get_dict())
    w.new_states(len(vs));w.set_init_state(0)
    xs={z:buddy.bdd_ithvar(w.register_ap(z)) for z in names}
    cache={}
    for i,v in enumerate(vs):
        k=frozenset(v)
        if k not in cache:cache[k]=cube(xs,k)
        w.new_edge(i,i+1 if i+1<len(vs) else j,cache[k])
    return w.intersects(a)
def normalize(a):
    if type(a)==str:return a
    if a[:2]==('U','TRUE'):return ('F',normalize(a[2]))
    if a[:2]==('V','FALSE'):return ('G',normalize(a[2]))
    assert a[0]!='V'
    return (a[0],*(normalize(x) for x in a[1:]))
def smv_formula(s):
    s=re.sub(r'\((input|output) = (\w+)\)',lambda m:m[1][0]+':'+m[2],s)
    tokens=re.findall(r'[io]:\w+|TRUE|FALSE|[XFG!&|UV()]',s)
    assert ''.join(tokens)==''.join(s.split())
    buf=[]
    for t in tokens:
        if t!=')':
            if t not in ('(','U','V','&','|','G','X','F','!'):
                while buf and buf[-1] in ('G','X','F','!'):t=(buf.pop(),t)
            buf.append(t);continue
        k=len(buf)-1
        while buf[k]!='(':k-=1
        a=buf[k+1:]
        if len(a)==1:node=a[0]
        elif len(a)==2:
            assert a[0] in ('X','G','F','!')
            node=tuple(a)
        else:
            assert len(a)==3 and a[1] in ('V','U','&','|'),(a,s)
            node=(a[1],a[0],a[2])
        del buf[k:]
        while buf and buf[-1] in ('G','X','F','!'):node=(buf.pop(),node)
        buf.append(node)
    f,=buf
    return f
def from_smv(m):
    data=(Path('upstream/RERS_LTL')/(m+'.nusmv')).read_bytes()
    head=data[:data.index(b'next(state)')].decode('ascii')
    assert 'init(input) := null;' in head and 'init(state) := 0;' in head
    initial=re.search(r'init\(output\) := (\w+);',head)[1]
    tail=data[data.index(b'INVAR'):].decode('ascii')
    assert '!(input = null & output = null)' in tail and '!(input != null & output != null)' in tail
    vals={}
    for row in tail.splitlines():
        if row.startswith('LTLSPEC '):
            name,formula=row.split(' := (G (output != error)) -> X ')
            key=name.split()[-1];assert key not in vals
            vals[key]=smv_formula(formula)
    assert set(vals)=={'p'+str(i) for i in range(20)}
    return initial,vals
def dot(m):
    file=Path('upstream/dot')/(m+'.dot')
    init=[]; states=set(); counts=collections.defaultdict(int); alpha={}; edges=[];total=0
    match=re.compile(r'^\s*"(\d+)"\s*->\s*"(\d+)"\s*\[label="(\w+)/(\w+)"\];').match
    for line in file.open():
        if '->' not in line:
            if 'shape="circle"' in line:states.add(int(line.split('"')[1]))
            continue
        if '__start0' in line:
            init.append(int(line.split('"')[1]));continue
        s,t,i,o=match(line).groups()
        s,t=int(s),int(t)
        bit=1<<alpha.setdefault(i,len(alpha))
        assert not counts[s]&bit and s in states and t in states
        counts[s]|=bit;total+=1
        if o!='error':edges.append((s,'i:'+i,'o:'+o,t))
    n=len(states)
    assert init==[0] and states==set(range(n)) and n*len(alpha)==total
    return n,edges,total
def walk(edges,ids,k):
    states=[0]; events=[]
    for i in ids:
        assert 0<=i<len(edges)
        s,a,b,t=edges[i];assert states[-1]==s and b!='o:error'
        states.append(t);events.extend((a,b))
    assert 0<=k<len(ids) and states[-1]==states[k]
    return states,events
def from_inputs(edges,x):
    reverse={(s,i[2:]):k for k,(s,i,o,t) in enumerate(edges)}
    ids=[];s=0
    for a in x['inputs']:
        e=reverse[s,a];ids.append(e);s=edges[e][-1]
    st,v=walk(edges,ids,x['loop'])
    return [{z} for z in v],2*x['loop']
def live(edges):
    rev=collections.defaultdict(set);children=collections.defaultdict(set)
    for s,a,b,t in edges:rev[t].add(s);children[s].add(t)
    q=list(set(rev)-set(children))
    while q:
        x=q.pop()
        for z in rev[x]:
            children[z].discard(x)
            if not children[z]:q.append(z)
    assert children[0]
    visited={0};q=[0]
    while q:
        s=q.pop()
        for t in children[s]-visited:visited.add(t);q.append(t)
    return {a for s,i,o,t in edges if s in visited and t in visited for a in (i,o)}
class Product:
    def __init__(self,model,aps):
        self.names=sorted(aps)
        self.model=model
        if model is None:return
        self.n,self.edges,_=model
        g=self.g=spot.make_twa_graph()
        g.new_states(self.n+len(self.edges));g.set_init_state(0)
        variables={p:buddy.bdd_ithvar(g.register_ap(p)) for p in self.names}
        base=cube(variables,())
        labels={p:cube(variables,(p,)) for p in self.names}
        for k,(s,i,o,t) in enumerate(self.edges,self.n):
            g.new_edge(s,k,labels.get(i,base));g.new_edge(k,t,labels.get(o,base))
    def decide(self,f):
        assert leaves(f)<=set(self.names)
        source=infix(f)
        a=spot.translate(source,'TGBA')
        p=spot.product(self.g,a) if self.model else a
        r=p.accepting_run()
        rec=dict(formula=source,spot=spot.version(),automaton=[a.num_states(),a.num_edges()],product=[p.num_states(),p.num_edges()],status='EMPTY')
        if not r:return rec
        run=[*r.prefix,*r.cycle];j=len(r.prefix)
        if self.model:
            mapping=p.get_product_states()
            states=[mapping[p.state_number(u.s)][0] for u in run]
            if j%2:states.append(states[j]);j+=1
            assert len(states)%2==0
            ids=[z-self.n for z in states[1::2]]
            st,ev=walk(self.edges,ids,j//2)
            assert st[:-1]==states[::2]
            vs=[{x} for x in ev]
            rec.update(edges=ids,states=st,events=ev,loop=j//2)
        else:
            vs=[]
            for part in run:
                b=part.label;s=set()
                for x in self.names:
                    bit=buddy.bdd_ithvar(a.register_ap(x))
                    if (b & (-bit))!=buddy.bddfalse:b&=-bit
                    else:s.add(x);b&=bit
                assert b!=buddy.bddfalse
                vs.append(s)
        assert eval_at(f,vs,j) and word_test(a,self.names,vs,j)
        rec.update(status='WITNESS',aps=self.names,entry=j,values=[[int(x in row) for x in self.names] for row in vs],domain='model' if self.model else 'formal_boolean',first_wrong=0)
        return rec
def witness(q):
    return [{x for x,b in zip(q['aps'],row,strict=True) if b} for row in q['values']],q['entry']
