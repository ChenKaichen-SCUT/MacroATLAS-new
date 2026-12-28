"""Evaluation over actual vertex identities, including objects outside the root DAG."""
from source import ARITY,LABEL,formula,parse
from collections import Counter
import itertools,sys

class Violation(Exception): pass
def check(ok,kind,**context):
    if not ok: raise Violation(dict(kind=kind,**context))

def topology(spec,g):
    n=spec['n']; nodes=g['nodes']; root=g['root']; names=g['names']
    N=len(nodes); V=range(N)
    check(n<=N<=n+spec['C'],'scope',size=N,limit=n+spec['C'])
    check(type(root) is int and root in V,'root',node=root)
    counts=Counter()
    for i,(k,ch) in enumerate(nodes):
        check(isinstance(ch,list) and all(type(c) is int and c in V for c in ch),'dangling',node=i,ports=ch)
        if i<n: check(k=='x'+str(i) and not ch,'literal',node=i,label=k)
        else:
            check(k in spec['caps'],'disabled_label',node=i,label=k)
            check(len(ch)==ARITY[k],'arity',node=i,label=k,ports=ch)
            counts[k]+=1
            check(counts[k]<=spec['caps'][k],'population',node=i,label=k)
    check(names.keys()==spec['decl'].keys(),'binding_set',given=list(names))
    owner={}
    for name,base in spec['bases'].items():
        i=names[name]
        check(type(i) is int and i in V and i>=n and nodes[i][0]==spec['decl'][base],
              'binding_type',node=i,name=name)
        check(i==names[base] and owner.setdefault(i,base)==base,'binding_injection',node=i,name=name)
    order=[]; state=[0]*N
    def visit(i):
        check(state[i]!=1,'cycle',node=i)
        if state[i]==0:
            state[i]=1
            for j in nodes[i][1]: visit(j)
            state[i]=2; order.append(i)
    for i in V: visit(i)
    return order

def expansion(g):
    cache={}
    def get(i):
        if i not in cache:
            k,ch=g['nodes'][i]; cache[i]=(k,*(get(c) for c in ch))
        return cache[i]
    return get(g['root'])

def relation_check(parsed,g,stats):
    s=parsed['inv']; nodes=g['nodes']; n=s['n']; N=len(nodes); root=g['root']
    def singles(ids): return {(i,) for i in ids}
    one=lambda x:{(x,)}
    U=singles(range(N)); A=singles(range(n))
    L={(i,ch[0]) for i,(_,ch) in enumerate(nodes) if ch}
    R={(i,ch[1]) for i,(_,ch) in enumerate(nodes) if len(ch)==2}
    E=L|R
    env={'DAGNode':U,'Literal':A,'root':one(root),'l':L,'r':R,'none':set()}
    for k in ARITY: env[k]=set()
    for i,(k,ch) in enumerate(nodes): env.setdefault(k,set()).add((i,))
    env.update({k:one(i) for k,i in g['names'].items()})
    def join(a,b):
        return {p[:-1]+q[1:] for p in a for q in b if p[-1]==q[0]}
    def close(e,reflexive):
        reach=e|{(i,i) for i in range(N)} if reflexive else set(e)
        while True:
            more=join(reach,e)-reach
            if not more: return reach
            reach.update(more)
    inclusive=close(E,True); strict=inclusive-{(i,i) for i in range(N)}
    reached=join(env['root'],inclusive)
    stats.update(edges=sorted(E),reachable=sorted(i for i, in reached),retained=[],vector=[len(E)])
    check(E,'implicit_minsome',node=root)
    def evaluate(t,scope,owner=None,qualified=False):
        k,*args=t
        def ev(x): return evaluate(x,scope,owner)
        def enforce(y):
            if not y: raise Violation(dict(kind='failed_fact',span=parsed['loc'][id(t)],node=owner,
                    bindings={k:sorted(v) for k,v in scope.items()},expr=t))
        if k=='ref':
            name=args[0]
            if name in scope: return scope[name]
            if name in ('l','r') and owner is not None and not qualified: return join(one(owner),env[name])
            return env[name]
        if k=='block':
            for a in args:
                if not ev(a):
                    raise Violation(dict(kind='failed_fact',span=parsed['loc'][id(a)],node=owner,
                        bindings={k:sorted(v) for k,v in scope.items()},expr=a))
            return True
        if k=='all':
            name,pool,body=args
            for elem in sorted(ev(pool)):
                ctx={**scope,name:{elem}}
                if not evaluate(body,ctx,owner):
                    raise Violation(dict(kind='universal',span=parsed['loc'][id(body)],node=elem[0],expr=body,
                                         bindings={k:sorted(v) for k,v in ctx.items()}))
            return True
        if k=='maxsome':
            retained=ev(args[1]); stats.update(retained=sorted(retained),vector=[len(retained),len(E)])
            enforce(retained); return True
        a=ev(args[0])
        if k=='lone': return len(a)<=1
        if k=='no': return not a
        if k=='~': return {(j,i) for i,j in a}
        if k in ('*','^'): return close(a,k=='*')
        if k=='childrenAndSelfOf': return join(a,inclusive)
        if k=='childrenOf': return join(a,strict)
        if k=='subDAG':
            reach=join(a,inclusive); return {(i,j) for i,j in E if (i,) in reach}
        if k=='.': return join(a,evaluate(args[1],scope,owner,True))
        b=ev(args[1])
        if k=='in': return a<=b
        if k=='=': return a==b
        if k=='+': return a|b
        if k=='&': return a&b
        if k=='-': return a-b
        if k=='->': return {i+j for i in a for j in b}
        if k=='or': return a or b
        if k=='and': return a and b
        raise ValueError(t)
    for name,fact in s['facts']: evaluate(fact,{},g['names'][name] if name else None)
    assert len(stats['vector'])==1+(s['objective']=='maxR_minE')

def samples(s,g,order):
    for line,positive,j,bits in s['rows']:
        h=len(bits); times=set(range(h)); values={}
        def pre(x):
            out={t-1 for t in x if t}
            if j in x: out.add(h-1)
            return out
        def until(left,right):
            old=set()
            while True:
                v=right|(left & pre(old))
                if v==old: return v
                old=v
        for i in order:
            k,ch=g['nodes'][i]
            if i<s['n']: v={t for t in times if bits[t][i]=='1'}
            else:
                a=values[ch[0]]
                if len(ch)>1: b=values[ch[1]]
                if k=='Neg': v=times-a
                elif k=='And': v=a&b
                elif k=='Or': v=a|b
                elif k=='Imply': v=(times-a)|b
                elif k=='X': v=pre(a)
                elif k=='F': v=until(times,a)
                elif k=='G': v=times-until(times,times-a)
                elif k=='Until': v=until(a,b)
                else: raise ValueError(k)
            values[i]=v
        truth=0 in values[g['root']]
        check(truth==positive,'sample',line=line,positive=positive,loop=j,position=0,actual=truth,node=g['root'])

def assess(parsed,g,printed=None):
    out={'witness':g,'source_valid':False}
    try:
        order=topology(parsed['inv'],g); ast=expansion(g)
        out['root_ast']=ast; out['print_match']=printed is None or ast==printed
        relation_check(parsed,g,out)
        samples(parsed['inv'],g,order)
        out['source_valid']=True
    except Violation as error: out['violation']=error.args[0]
    return out

def interpret(parsed,ast,explicit=None):
    """Enumerate restricted-growth partitions of preorder occurrences, then name injections."""
    s=parsed['inv']; n=s['n']; occ=[]; leaves={'x'+str(i):i for i in range(n)}
    def record(t):
        k=t[0]
        if k in leaves and len(t)==1: return ('ap',leaves[k])
        check(k in s['caps'] and len(t)==ARITY[k]+1,'formula_signature',term=t)
        i=len(occ); occ.append(None); occ[i]=(t,[record(x) for x in t[1:]])
        return ('op',i)
    try: top=record(ast)
    except Violation as ex: return dict(source_valid=False,violation=ex.args[0])
    ap=[[x,[]] for x in leaves]
    first=None; attempts=0; shapes=0
    def assignments(i,lab,labels):
        if i==len(occ): yield list(lab); return
        t=occ[i][0]
        if explicit is None:
            candidates=[j for j,a in enumerate(labels) if a==t]+[len(labels)]
        else: candidates=[explicit[i]]
        for j in candidates:
            new=j==len(labels)
            if (new and j>=s['C']) or (not new and labels[j]!=t): continue
            if new: labels.append(t)
            lab.append(j); yield from assignments(i+1,lab,labels); lab.pop()
            if new: labels.pop()
    def bind(keys,nodes,env):
        if not keys:
            yield {name:env[base] for name,base in s['bases'].items()}; return
        k=keys[0]
        for i,(label,_) in enumerate(nodes):
            if label==s['decl'][k] and i not in env.values():
                yield from bind(keys[1:],nodes,{**env,k:i})
    for ids in assignments(0,[],[]):
        def ix(x): return x[1] if x[0]=='ap' else n+ids[x[1]]
        nodes=ap+[None]*(1+max(ids,default=-1)); possible=True
        for i,(t,ch) in enumerate(occ):
            p=n+ids[i]; item=[t[0],list(map(ix,ch))]
            if nodes[p] is not None and nodes[p]!=item: possible=False; break
            nodes[p]=item
        if not possible: continue
        shapes+=1
        bases=[k for k,v in s['bases'].items() if k==v]
        for eta in bind(bases,nodes,{}):
            attempts+=1; g=dict(nodes=nodes,root=ix(top),names=eta)
            out=assess(parsed,g,ast)
            if out['source_valid']: return dict(out,representations=shapes,interpretations=attempts)
            if first is None: first=out
            if out['violation']['kind']=='sample':
                return dict(out,representations=shapes,interpretations=attempts,reason='ordered AST truth invariant')
    return dict(first or dict(source_valid=False,violation=dict(kind='no_legal_identity_or_capacity')),
                representations=shapes,interpretations=attempts)
