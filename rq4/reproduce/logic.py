"""RERS parser, lasso semantics and independent Spot products."""
import re
from functools import lru_cache
import spot, buddy
from models import *

OPS={'!':'Neg','F':'F','G':'G','X':'X','U':'Until','&':'And','|':'Or','->':'Imply'}
def parse(text):
    # In this archive every infix operation has its own parentheses.
    toks=re.findall(r'->|[()!&|]|[a-zA-Z0-9_]+',text)
    assert ''.join(toks)==''.join(text.split())
    tokens=iter(toks)
    def exp():
        t=next(tokens)
        if t=='(':
            a=exp();op=next(tokens)
            if op==')':return a
            assert op in ('U','WU','R','&','|','->')
            b=exp();assert next(tokens)==')'
            return op,a,b
        if t in ('X','F','G','!'):return t,exp()
        assert t[0] in 'io' or t in ('true','false'),t
        return t
    out=exp();assert next(tokens,None) is None
    return out

def normalize(a):
    if isinstance(a,str):return a
    op,*args=a
    b=tuple(map(normalize,args))
    if op=='WU':return '|',('U',*b),('G',b[0])
    if op=='U' and b[0]=='true':return 'F',b[1]
    if op=='R' and b[0]=='false':return 'G',b[1]
    if op=='R':return '!',('U',('!',b[0]),('!',b[1]))
    return (op,*b)

def sub(a):
    yield a
    if not isinstance(a,str):
        for x in a[1:]:yield from sub(x)
def atoms(a):
    return sorted({x for x in sub(a) if isinstance(x,str)}-{'true','false','?1'})
def size(a):
    return len({x for x in sub(a) if not isinstance(x,str)})
def infix(a):
    if isinstance(a,str):return {'true':'1','false':'0'}.get(a,'"'+a+'"')
    op,*xs=a
    if len(xs)==1:return '('+op+' '+infix(xs[0])+')'
    return '('+infix(xs[0])+' '+{'WU':'W'}.get(op,op)+' '+infix(xs[1])+')'
def prefix(a):
    if isinstance(a,str):return a
    return a[0]+'('+','.join(map(prefix,a[1:]))+')'
def tup(x):
    return tuple(map(tup,x)) if type(x)==list else x
def replace(a,d):
    if isinstance(a,str):return d.get(a,a)
    return (a[0],*(replace(x,d) for x in a[1:]))

def truth(a,events,j):
    """Bit t is the value at position t, including all-zero projections."""
    n=len(events); assert 0<=j<n
    full=(1<<n)-1
    def nxt(m):return m>>1|(((m>>j)&1)<<(n-1))
    @lru_cache(None)
    def ev(x):
        if x=='true':return full
        if x=='false':return 0
        if isinstance(x,str):return sum(1<<i for i,v in enumerate(events) if x==v)
        op=x[0];l=ev(x[1])
        if op=='!':return full^l
        if op=='X':return nxt(l)
        if op in ('F','G'):
            r=l;l=full if op=='F' else 0
        else:r=ev(x[2])
        if op=='->':return (full^l)|r
        if op=='&':return l&r
        if op=='|':return l|r
        assert op in ('U','R','WU','G','F')
        z=0 if op in ('F','U') else full
        while True:
            w=r&(l|nxt(z)) if op in ('R','G') else r|(l&nxt(z))
            if z==w:return z
            z=w
    return ev(a)

def val(a,events,j):return bool(truth(a,events,j)&1)
def cube_map(aut,aps):
    vs={x:buddy.bdd_ithvar(aut.register_ap(x)) for x in aps}
    out={}
    for e in [None]+list(aps):
        m=buddy.bddtrue
        for a,v in vs.items():m=m&(v if a==e else -v)
        out[e]=m
    return out

def word_check(aut,aps,ev,j):
    w=spot.make_twa_graph(aut.get_dict()); w.new_states(len(ev));w.set_init_state(0)
    cm=cube_map(w,aps)
    for n,e in enumerate(ev):
        w.new_edge(n,n+1 if n+1<len(ev) else j,cm.get(e,cm[None]))
    return w.intersects(aut)

class Products:
    def __init__(self,k,aps):
        self.k=k
        self.g=g=spot.make_twa_graph()
        g.new_states(k.n+len(k.edges));g.set_init_state(k.start)
        self.aps=sorted(aps)
        cm=cube_map(g,self.aps)
        for e,(a,i,o,b) in enumerate(k.edges):
            g.new_edge(a,k.n+e,cm.get(i,cm[None]))
            g.new_edge(k.n+e,b,cm.get(o,cm[None]))
    def test(self,f):
        a=spot.translate(f,'TGBA')
        p=spot.product(self.g,a)
        r=p.accepting_run()
        s=dict(formula=f,automaton=[a.num_states(),a.num_edges()],product=[p.num_states(),p.num_edges()],exists=bool(r))
        if r:
            mapping=p.get_product_states()
            path=[mapping[p.state_number(i.s)][0] for i in list(r.prefix)+list(r.cycle)]
            j=len(r.prefix)
            # A cycle starting at an output is rotated one event ahead.
            if j%2:path.append(path[j]);j+=1
            assert not len(path)%2 and j<len(path)
            edges=[v-self.k.n for v in path[1::2]]
            assert min(edges)>=0
            st,ev=self.k.walk(edges,j//2)
            assert path[::2]==st[:-1]
            s.update(edges=edges,loop=j//2)
        return s

def properties(k):
    solution={int(a):b=='true' for a,b in csv.reader(k.file('*.csv').open())}
    rows=[]
    for line,t in enumerate(k.props):
        if not t or t.startswith('#'):continue
        pid=int(re.match(r'#(\d+):',k.props[line-1])[1])
        orig=parse(t);phi=normalize(orig)
        assert set(atoms(orig))<=set(k.aps)
        assert not set(sub(phi))&{'false','true'}
        f=infix(phi)
        assert spot.are_equivalent(spot.formula(infix(orig)),spot.formula(f))
        prod=Products(k,atoms(phi))
        pos=prod.test(f)
        neg=prod.test('!('+f+')')
        for witness in [pos,neg]:
            if witness['exists']:
                ev=k.walk(witness['edges'],witness['loop'])[1]
                j=witness['loop']*2
                assert val(phi,ev,j)==(witness is pos)
                assert truth(phi,ev,j)==truth(orig,ev,j)
        group=next((x['language_group'] for x in rows if spot.are_equivalent(spot.formula(f),spot.formula(x['pos']['formula']))),pid)
        rows.append(dict(id=pid,line=line+1,text=k.props[line-1],raw=t,orig=orig,phi=phi,
                         size=size(phi),official=solution[pid],match=solution[pid]==(not neg['exists']),
                         pos=pos,neg=neg,language_group=group))
    assert sorted(solution)==sorted(x['id'] for x in rows)
    return rows

if __name__=='__main__':
    for m in ['m217','m34','m85']:
        k=Model(m);rows=properties(k)
        print(m,len(rows),c.Counter((x['official'],x['pos']['exists'],x['neg']['exists']) for x in rows))
        print('conflicts',[x['id'] for x in rows if not x['match']])
        print('dual',[(x['id'],x['size']) for x in rows if x['pos']['exists'] and x['neg']['exists']])
        save('audit/'+m+'/properties.json',rows)
