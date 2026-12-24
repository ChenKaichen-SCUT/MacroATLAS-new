"""Freeze holes/faults before selecting examples. No learner imports here."""
from shared import *
def positions(a,p=()):
    yield p,a
    if not isinstance(a,str):
        for i,x in enumerate(a[1:],1):yield from positions(x,p+(i,))
def cut(a,p):
    if not p:return '?1'
    return tuple(cut(x,p[1:]) if i==p[0] else x for i,x in enumerate(a))
def sketch(a,key):
    choices=[]
    total=sum(not isinstance(x,str) for x in sub(a))
    for path,x in positions(a):
        if not path:continue
        b=cut(a,path)
        if not atoms(b) or not size(b):continue
        n=sum(not isinstance(u,str) for u in sub(x))
        category=(x in set(sub(b)),not (n and .25<=n/total<=.75),n==0)
        choices.append((category,key('hole',path),path,b))
    if not choices:return None
    category,_,p,b=min(choices)
    assert matches(b,a) and list(sub(b)).count('?1')==1
    return dict(type='AP_ONLY' if category[2] else 'OTHER' if category[1] else 'MAIN',path=p,mask=b,rank=category)

def named(phi):
    counts=c.Counter();seen={};nodes={}
    def make(a):
        if isinstance(a,str):return a
        if a not in seen:
            name=OPS[a[0]]+str(counts[a[0]]);counts[a[0]]+=1
            seen[a]=name
            nodes[name]=[]
            nodes[name]=list(map(make,a[1:]))
        return seen[a]
    return make(phi),nodes
def formula(root,graph):
    active=set();cache={}
    def visit(n):
        if n in active:raise ValueError('cycle')
        if n not in graph:return n
        if n not in cache:
            active.add(n);cache[n]=(LABELS[n.rstrip('0123456789')],*map(visit,graph[n]));active.remove(n)
        return cache[n]
    a=visit(root)
    if set(cache)!=set(graph):raise ValueError('detached operator')
    return a

def inject(k,a,key):
    root,base=named(a)
    fixed=(root,0,base[root][0])
    assert formula(root,base)==a
    choices=[[],[],[]];bad=[];editable=0
    for n,ls in base.items():
        if n!=root and n.startswith(('Imply','Until')) and ls[0]!=ls[1]:
            choices[1].append([n,-1,None])
        for u,x in enumerate(ls):
            if (n,u)==fixed[:2]:continue
            editable+=1
            if x not in base:
                for y in k.aps:
                    if x!=y:choices[0].append([n,u,y])
            choices[2].extend([n,u,y] for y in list(base)+atoms(a) if y!=x and (x in base or y in base))
    offset=int(key('fault-class',0)[0],16)%3
    for i in range(3):
        t=(i+offset)%3
        for n,u,y in sorted(choices[t],key=lambda x:key('fault-'+str(t),x)):
            b={h:v[:] for h,v in base.items()}
            if u<0:b[n].reverse()
            else:b[n][u]=y
            try:beta=formula(root,b)
            except ValueError as e:
                bad.append([n,u,y,str(e)]);continue
            assert b[root][0]==fixed[2] and size(beta)<=15
            pr=Products(k,set(atoms(a)+atoms(beta)))
            criteria=[]
            for op in (' xor ',' <-> '):
                proof=pr.test(infix(a)+op+infix(beta))
                if not proof['exists']:break
                events=k.walk(proof['edges'],proof['loop'])[1]
                assert (val(a,events,proof['loop']*2)==val(beta,events,proof['loop']*2))==bool(criteria)
                criteria.append(proof)
            if len(criteria)<2:
                bad.append([n,u,y,'no agreement' if criteria else 'unobservable']);continue
            return dict(type=['AP_REWIRE','SWAP_NONCOMMUTATIVE','CHILD_REWIRE'][t],root=root,fixed=fixed,
                        editable=editable,original=base,damaged=b,beta=beta,mutation=[n,u,y],rejected=bad,criteria=criteria)
    return dict(reason='NO_OBSERVABLE_FAULT' if editable else 'NO_EDITABLE_EDGE',rejected=bad)

def to_public(k,phi,plan,key):
    used=set(atoms(phi)+atoms(plan.get('beta',phi)))
    active={x for a,i,o,b in k.edges if a in k.access and b in k.close for x in (i,o)}
    extra=sorted(set(k.aps)-used,key=lambda a:(a not in active,key('extra',a)))[:2]
    aps=sorted(used|set(extra),key=lambda x:key('ap',x))
    rename={a:'x'+str(i) for i,a in enumerate(aps)}
    lines=[];facts=[]
    if 'mask' in plan:
        mask=replace(plan['mask'],rename)
        for path,a in positions(mask):
            if a=='?1':continue
            expr='root'+''.join('.l' if i==1 else '.r' for i in path)
            facts.append(expr+(' = '+a if isinstance(a,str) else ' in '+OPS[a[0]]))
        visible=dict(mask=mask)
    else:
        root,graph=plan['root'],plan['damaged']
        assert plan['fixed'][1]==0
        fixed=rename.get(plan['fixed'][2],plan['fixed'][2])
        lines=['one sig '+n+' extends '+n.rstrip('0123456789')+' {}' for n in graph]
        facts=['root = '+root,root+'.l = '+fixed]+[n+' in root.*(l+r)' for n in graph]
        relations={n:[rename.get(x,x) for x in v] for n,v in graph.items()}
        pairs=sorted({(n,x) for n,v in relations.items() for x in v})
        facts.append('maxsome[2] subDAG[root] & ('+' + '.join(n+'->'+x for n,x in pairs)+')')
        visible=dict(root=root,fixed=fixed,pairs=pairs)
    code='\n'.join(lines+['fact {']+['    '+x for x in facts]+['}'])+'\n'
    return aps,visible,code

def choose(k,r,kind):
    key=lambda a,b:rank(k.name,r['id'],kind,a,b)
    phi=tup(r['phi'])
    if not (r['pos']['exists'] and r['neg']['exists']):return dict(reason='CONSTANT_ON_MODEL')
    if size(phi)>15:return dict(reason='REF_OUT_OF_SCOPE')
    p=(sketch(phi,key) or dict(reason='NO_HOLE')) if kind=='completion' else inject(k,phi,key)
    if 'reason' not in p:
        aps,v,code=to_public(k,phi,p,key)
        p.update(aps=aps,visible=v,code=code,phi=phi,orig=tup(r['orig']))
    return p
