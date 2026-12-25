"""Fixed-graph verifier. Receives all operators, including detached components."""
from oracle import frozen,locations,leaves,replace,text
from collections import Counter
import re,hashlib,json
labels={'Neg':'!','Imply':'->','G':'G','F':'F','X':'X','Until':'U','Or':'|','And':'&'}
def cost(f):return len({v for p,v in locations(f) if type(v)!=str})
def holes(mask,f):
    now=dict(locations(f))
    for path,node in locations(mask):
        if node=='?1':continue
        x=now[path]
        if isinstance(node,str):assert x==node,path
        else:assert type(x)!=str and node[0]==x[0],path
def graph(root,nodes,spec,aps,q,scope=None):
    assert len(set(aps))==len(aps) and not set(nodes)&set(aps)
    assert root in nodes and len(nodes)<=q
    old=spec.get('names',{})
    assert old.keys()<=nodes.keys()
    if scope is not None:
        assert scope<=q+len(aps) and len(nodes)+len(aps)<=max(scope,len(aps)+len(old))
        cnt=Counter(old.values())
        assert all(v<=max(scope,cnt[k]) for k,v in Counter(t for t,c in nodes.values()).items())
    memo={};visiting=set()
    def visit(x):
        if x in aps:return x
        if x in memo:return memo[x]
        assert x in nodes and x not in visiting,x
        visiting.add(x)
        op,kids=nodes[x]
        assert op in labels.values() and len(kids)==(1 if op in ('F','G','!','X') else 2)
        if x in old:assert labels[x.rstrip('0123456789')]==op==old[x]
        result=op,*(visit(y) for y in kids)
        memo[x]=result;visiting.remove(x)
        return result
    f=visit(root);reach=set(memo)
    for v in nodes:visit(v)
    E={(k,x) for k,(op,c) in nodes.items() for x in c}
    Er={(k,x) for k,x in E if k in reach}
    assert E and leaves(f)<=set(aps) and cost(f)<=len(nodes)
    details=dict(objects=len(nodes),visible=cost(f),global_edges=len(E),reachable_edges=len(Er),
                 detached=len(nodes)-len(reach),cost=[len(E)])
    if 'mask' in spec:
        assert not old
        holes(frozen(spec['mask']),f)
    else:
        assert old and root==spec['root'] and nodes[root][1][0]==spec['fixed'] and root in old
        if spec['all_required']:assert set(old)<=reach
        P=set(map(tuple,spec['pairs']))
        assert len(P)==len(spec['pairs']) and all(v in old and (x in old or x in aps) for v,x in P)
        r=len(P&Er)
        assert r>0
        fixed={(root,spec['fixed'])};assert fixed<=P
        details.update(cost=[r,len(E)],r=r,P=len(P),fixed=1,editable_kept=r-1,editable_total=len(P)-1,
              unreachable_old=sorted(old.keys()-reach),new_nodes=len(nodes)-len(old))
    return f,details
def audit(task):
    aps=task['aps'];x=['x'+str(i) for i,_ in enumerate(aps)]
    assert len(set(aps))==len(x) and len(x)<=26
    ref=frozen(task['phi']);s=task['spec'];q=task['q']
    assert q==(15 if task['track']=='RERS' else 16)
    rev=dict(zip(x,aps));root=task['root'];new=task['target']
    f,detail=graph(root,new,s,x,q)
    assert replace(f,rev)==ref
    assert len(list(locations(f)))<30
    if 'mask' in s:
        mask=replace(frozen(s['mask']),rev)
        h,=[path for path,u in locations(mask) if u=='?1']
        assert h and h==task['hole']
        v=dict(locations(ref))[h]
        assert type(v)!=str and leaves(mask)
        if task['track']=='RERS':
            assert cost(ref)<=4*cost(v)<=3*cost(ref) and v not in {z for p,z in locations(mask)}
        stimulus=text(mask).replace('?1','?' if task['track']=='RERS' else '?1')
    else:
        old=task['old']
        assert set(old)==set(s['names']) and s['all_required']==(task['track']=='RERS')
        b,d=graph(root,old,s,x,q)
        assert not d['detached'] and d['r']==d['P']==d['global_edges']
        assert replace(b,rev)==frozen(task['beta'])
        stimulus=text(replace(b,rev))
        delta=[(v,i,k,new[v][1][i]) for v,(_,ks) in old.items() for i,k in enumerate(ks) if k!=new[v][1][i]]
        detail.update(changes=delta,old=d)
        if task['track']=='RERS':
            assert set(old)==set(new) and all(v!=root for v,i,l,r in delta)
            if task['block']=='AP':
                (v,i,k,t),=delta
                assert k in rev and t in rev and rev[k][:2]==rev[t][:2]
            else:
                (v,i,k,l),(u,j,h,r)=delta
                assert k==r and h==l and k!=l
                if task['block']=='U':assert v==u and old[v][0]=='U'
                else:
                    assert task['block']=='XCH' and v!=u and h in old and k in old
                    def below(a,z):return a in new and (a==z or any(below(k,z) for k in new[a][1]))
                    assert not below(u,v) and not below(v,u)
    for key,val in [('reference_digest',text(ref)),('stimulus_digest',stimulus)]:
        assert hashlib.sha256(val.encode()).hexdigest()==task[key]
    return detail
