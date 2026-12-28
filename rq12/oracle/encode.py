"""Symbolic interpretation of Lark subtrees. No access to learner or concrete AST."""
from lark import Token
import z3 as z
from collections import defaultdict
from itertools import product

def plan(spec,claims,ranks):
    kind=claims['kind']; val=claims['threshold']; p=None; C=spec['C']
    if ranks:
        expression=ranks[0].children[0]
        if expression.data!='inter': raise ValueError('unproved retention maximum')
        a,b=expression.children
        if a.data!='function' or str(a.children[0])!='subDAG' or a.children[1].data!='identifier' or str(a.children[1].children[0])!='root':
            raise ValueError('expected reachable edge restriction')
        def count_pairs(t):
            if t.data=='plus': return sum(map(count_pairs,t.children))
            if t.data!='cross' or len(t.children)!=2: raise ValueError(t)
            for term in t.children:
                if term.data!='identifier': raise ValueError(term)
                x=str(term.children[0])
                if x not in spec['decl'] and x not in {'x%d'%j for j in range(spec['n'])}: raise ValueError(x)
            return 1
        p=count_pairs(b)
    if kind=='UNSAT' and val is None: return C,'whole feasibility domain',p
    if kind!='OPTIMAL' or len(val)!=(2 if ranks else 1) or any(type(x)!=int or x<=0 for x in val):
        raise ValueError('claim')
    if ranks and val[0]>p: raise ValueError('threshold exceeds syntactic bound')
    if ranks and val[0]<p: return C,'lexicographic improvement can increase cost',p
    return min(C,val[-1]-1),'e >= number of operators'+(' and retention at upper bound' if ranks else ''),p

def groups(v):
    buckets=defaultdict(list)
    for line,sign,j,w in v['rows']: buckets[len(w),j].append((line,sign,w))
    return buckets

def symbols(spec,m,buckets):
    return dict(ids='APs x0..x(n-1), then m ordered slots, sentinel -1',tags=list(spec['caps']),
        selectors='root, name_<identifier>, a<i> active, t<i> tag index, l<i> and r<i> ordered children',
        relations='q<i>_<j> inclusive reach where required. Membership tests over existing objects only.',
        time='V<group>_<id>_<time> bit b for b-th row in group, low bit first',
        shape_to_rows=[dict(index=g,h=h,j=j,rows=[row[0] for row in content]) for g,((h,j),content) in enumerate(buckets.items())])

T=z.BoolVal(True); F=z.BoolVal(False)
def any_of(xs):
    xs=list(xs)
    return z.Or(*xs) if xs else F
def all_of(xs):
    xs=list(xs)
    return z.And(*xs) if xs else T
def size(items): return z.Sum([z.If(b,1,0) for b in items]) if items else z.IntVal(0)
def combine(a,b):
    partial=defaultdict(list); right=defaultdict(list)
    for x,u in b.items(): right[x[0]].append((x[1:],u))
    for x,u in a.items():
        for y,v in right[x[-1]]: partial[x[:-1]+y].append(z.And(u,v))
    return {k:any_of(v) for k,v in partial.items()}

class Graph:
    def __init__(self,spec,m,add):
        self.s=spec; self.n=n=spec['n']; self.m=m; self.add=add
        self.ids=V=range(n+m); self.ops=O=range(n,n+m)
        self.alphabet=alpha=list(spec['caps'])
        self.act=A={i:(z.Bool('a%d'%i) if i>=n else T) for i in V}
        self.tag=tag={i:z.Int('t%d'%i) for i in O}
        self.left=L={i:z.Int('l%d'%i) for i in O}
        self.right=R={i:z.Int('r%d'%i) for i in O}
        self.root=z.Int('root'); self.reach=None
        self.eta={k:z.Int('name_'+k) for k in spec['decl']}
        self.kept=None
        binary=[k for k,t in enumerate(alpha) if t in ('And','Or','Imply','Until')]
        self.env=env={'Literal':{(i,):T for i in range(n)},'DAGNode':{(i,):A[i] for i in V},'none':{},
                      'l':{},'r':{},'root':{(i,):self.root==i for i in V}}
        self.edge=e={}
        for i in range(n): env['x%d'%i]={(i,):T}
        add(self.root>=0,self.root<n+m)
        for i in O:
            if i>n: add(z.Implies(A[i],A[i-1]))
            dual=any_of(tag[i]==k for k in binary)
            add(z.If(A[i],z.And(tag[i]>=0,tag[i]<len(alpha),L[i]>=0,L[i]<i,
                                 z.If(dual,z.And(R[i]>=0,R[i]<i),R[i]==-1)),
                     z.And(tag[i]==-1,L[i]==-1,R[i]==-1)))
            add(z.Implies(self.root==i,A[i]))
            for j in range(i):
                env['l'][i,j]=z.And(A[i],L[i]==j)
                env['r'][i,j]=z.And(A[i],R[i]==j)
                e[i,j]=z.Or(env['l'][i,j],env['r'][i,j])
        add(size([A[i] for i in O])<=spec['C'])
        for k,t in enumerate(alpha):
            env[t]={(i,):z.And(A[i],tag[i]==k) for i in O}
            add(size(list(env[t].values()))<=spec['caps'][t])
        bases=[]
        for key,base in spec['bases'].items():
            name=self.eta[key]
            env[key]={(i,):name==i for i in O}
            if key==base:
                bases.append(name)
                add(any_of(z.And(name==i,env[spec['decl'][base]][i,]) for i in O))
            else: add(name==self.eta[base])
        if len(bases)>1: add(z.Distinct(*bases))
        self.cost=size(list(e.values()))
        add(self.cost>=1)
    def paths(self,edges,reflexive,standard=False):
        if standard and self.reach is not None: rel=self.reach
        else:
            rel={}
            if all(i>j for i,j in edges):
                for i in self.ids:
                    rel[i,i]=self.act[i]
                    for j in range(i):
                        steps=[z.And(edges[i,k],rel[k,j]) for k in range(j,i) if (i,k) in edges and (k,j) in rel]
                        if not steps: continue
                        cell=z.And(self.act[i],self.act[j],any_of(steps))
                        if standard:
                            name=z.Bool('q%d_%d'%(i,j)); self.add(name==cell); cell=name
                        rel[i,j]=cell
            else:
                raise ValueError('non-descending closure outside inventory')
            if standard: self.reach=rel
        return rel if reflexive else {ij:value for ij,value in rel.items() if ij[0]!=ij[1]}
    def term(self,node,ctx,owner=None,explicit=False):
        k=str(node.data); args=node.children
        def ev(x): return self.term(x,ctx,owner)
        if k=='identifier':
            key=str(args[0])
            if key in ctx: return ctx[key]
            val=self.env[key]
            if key in ('l','r') and owner is not None and not explicit: return combine(self.env[owner],val)
            return val
        if k=='block': return all_of(ev(x) for x in args)
        if k=='forall':
            key,pool,test=args
            return all_of(z.Implies(guard,self.term(test,{**ctx,str(key):{entry:T}},owner)) for entry,guard in ev(pool).items())
        if k=='function':
            label,arg=args; seed=ev(arg)
            rel=self.paths(self.edge,str(label)!='childrenOf',True)
            descendants=combine(seed,rel)
            if str(label)=='subDAG':
                return {ij:z.And(b,descendants.get((ij[0],),F)) for ij,b in self.edge.items()}
            if str(label) not in ('childrenOf','childrenAndSelfOf'): raise ValueError(label)
            return descendants
        p=ev(args[0])
        if k=='retention':
            if self.kept is not None: raise ValueError(k)
            self.kept=size(list(p.values())); return self.kept>=1
        if k=='absent': return z.Not(any_of(p.values()))
        if k=='unique': return size(list(p.values()))<=1
        if k=='inverse': return {(j,i):v for (i,j),v in p.items()}
        if k in ('star','positive'):
            child=args[0]
            std=child.data=='plus' and all(a.data=='identifier' for a in child.children) and {str(a.children[0]) for a in child.children}=={'l','r'} and owner is None
            return self.paths(p,k=='star',std)
        if k=='join': return combine(p,self.term(args[1],ctx,owner,True))
        q=ev(args[1])
        if k=='conjunction': return z.And(p,q)
        if k=='disjunction': return z.Or(p,q)
        if k=='cross': return {i+j:z.And(x,y) for i,x in p.items() for j,y in q.items()}
        if k=='subset': return all_of(z.Implies(x,q.get(i,F)) for i,x in p.items())
        if k=='equal': return all_of(p.get(i,F)==q.get(i,F) for i in sorted(p.keys()|q.keys()))
        if k=='plus': return {i:z.Or(p.get(i,F),q.get(i,F)) for i in sorted(p.keys()|q.keys())}
        if k=='minus': return {i:z.And(x,z.Not(q.get(i,F))) for i,x in p.items()}
        if k=='inter': return {i:z.And(p[i],q[i]) for i in sorted(p.keys()&q.keys())}
        raise ValueError(k)
    def temporal(self,buckets):
        for group,((h,j),rows) in enumerate(buckets.items()):
            w=len(rows); zero=z.BitVecVal(0,w); ones=z.BitVecVal((1<<w)-1,w)
            def pack(bits): return z.BitVecVal(sum(1<<k for k,b in enumerate(bits) if b),w)
            follow=[i+1 if i+1<h else j for i in range(h)]
            future=[]
            for start in range(h):
                path=[]; i=start
                while i not in path: path.append(i); i=follow[i]
                future.append(path)
            table=[[pack(row[t][i]=='1' for _,_,row in rows) for t in range(h)] for i in range(self.n)]
            def read(index,t):
                v=zero
                for i,r in enumerate(table): v=z.If(index==i,r[t],v)
                return v
            for i in self.ops:
                left=[read(self.left[i],t) for t in range(h)]
                right=[read(self.right[i],t) for t in range(h)]
                truth=[]
                for t,path in enumerate(future):
                    a,b=left[t],right[t]
                    vals={'X':left[follow[t]],'Neg':~a,'And':a&b,'Or':a|b,'Imply':(~a)|b}
                    if any(x in self.alphabet for x in ('F','G','Until')):
                        alw=ones; some=zero; witness=zero
                        for u in path:
                            if 'Until' in self.alphabet: witness=witness | (alw & right[u])
                            alw=alw & left[u]
                            if 'F' in self.alphabet: some=some | left[u]
                        vals.update(F=some,G=alw,Until=witness)
                    value=zero
                    for k,name in enumerate(self.alphabet): value=z.If(self.tag[i]==k,vals[name],value)
                    cell=z.BitVec('V%d_%d_%d'%(group,i,t),w)
                    self.add(cell==value); truth.append(cell)
                table.append(truth)
            self.add(read(self.root,0)==pack(sign for _,sign,_ in rows))
    def decode(self,model):
        def val(x): return model.eval(x,model_completion=True).as_long()
        nodes=[['x%d'%i,[]] for i in range(self.n)]
        for i in self.ops:
            if z.is_true(model.eval(self.act[i],model_completion=True)):
                assert i==len(nodes)
                t=val(self.tag[i]); assert 0<=t<len(self.alphabet)
                l,r=val(self.left[i]),val(self.right[i])
                nodes.append([self.alphabet[t],[l]+([] if r==-1 else [r])])
        return dict(nodes=nodes,root=val(self.root),names={k:val(v) for k,v in self.eta.items()})

def encode(spec,clauses,buckets,claim,m,solver):
    if m<spec['c']:
        solver.add(z.BoolVal(False)); return None
    graph=Graph(spec,m,solver.add)
    for owner,expr in clauses: solver.add(graph.term(expr,{},owner))
    if (graph.kept is not None)!=(spec['objective']=='maxR_minE'): raise ValueError('objective binding')
    graph.temporal(buckets)
    if claim['kind']=='OPTIMAL':
        threshold=claim['threshold']
        if spec['objective']=='minE': solver.add(graph.cost<threshold[0])
        else:
            r,e=threshold
            solver.add(z.Or(graph.kept>r,z.And(graph.kept==r,graph.cost<e)))
    elif claim['kind']!='UNSAT': raise ValueError('unknown claim')
    return graph
