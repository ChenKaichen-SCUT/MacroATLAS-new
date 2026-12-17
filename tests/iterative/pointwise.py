"""Independent witnesses and assignment sets on deliberately tiny finite domains."""
from itertools import product
from collections import Counter
from pathlib import Path
import sys, json
from release import domain,blocks,frontend,encoding
from release.search import config
from release.gates import Circuit
from audit5.source import read_bytes,verify_graph

def problem(code,q=3,ops='F,G,U',**kw):
    raw=json.dumps(dict(schema=1,trace='p',B=1+q,**kw)).encode()
    data=f'1::0---0::0---{ops}---[{q}]------{code}'.encode()
    p=frontend.compile_bytes(raw,data)
    assert p==read_bytes(raw,data)
    return p

def evaluate(p,tail=(),root=0,names=None,implicit=False):
    a=domain.allocate(p,p['B'])
    g=dict(nodes=[['x0',[]]]+[[o,list(args)] for o,*args in tail],root=root,names=names or {})
    x=domain.verify(p,a,g,'atlas-release',implicit,True)
    y=verify_graph(p,p['B'],g,default=implicit)
    assert all(x[k]==v for k,v in y.items())
    return x

def fixed():
    for t,v in [('all v:F | v in F and some G',True),
                ('(all v:F | v in F) and some G',False),
                ('all v:F | v in F some G',False)]:
        assert evaluate(problem('fact {'+t+'}'))['structural']==v
    body='childrenAndSelfOf[root.l]'
    holes='(childrenAndSelfOf[root.l.l]+childrenAndSelfOf[root.l.r.l])'
    for x,y in [(body,holes),(holes,body),(body,body),(holes,holes)]:
        p=problem('fact {all a:'+x+' | some '+y+' and root in G}')
        bd=domain.bound(p,domain.allocate(p,4),'atlas-release',True)
        assert evaluate(p)['structural'] and not bd['facts'] and not bd['conflict']
    p=problem('fact {all a:'+body+' | some '+holes+'} fact {all a:'+holes+' | some '+body+'}')
    assert evaluate(p)['structural'] and not evaluate(p,[('G',0)],1)['structural']
    for n,test in enumerate(['root in F','root=F']):
        p=problem('fact {'+test+'}')
        assert evaluate(p,[('F',0)],1)['structural']
        v=evaluate(p,[('F',0),('F',1)],1)
        assert v['structural']==(n==0) and v['mask']==[True,True,False]
    p=problem('fact {#*l=6 #^l=3 #iden=3 ancestorsOf[x0]=F+G some (G->root & l)}')
    # Parenthesize product under intersection. Product binds tighter than &.
    assert evaluate(p,[('F',0),('G',1)],1)['structural']
    p=problem('one sig A,B extends F {} fact {root=A}',0)
    a=domain.allocate(p,1)
    assert a['effective']==3 and a['signatures']['F']['cap']==2
    assert evaluate(p,[('F',0),('F',0)],1,dict(A=1,B=2))['structural']
    p=problem('one sig A extends F {} one sig B,C extends A {} fact {root=A}',1)
    assert domain.allocate(p,2)['impossible']
    p=problem('''one sig A extends Until {} one sig L extends A {}
        fact {root=A (no G => maxsome[3] F else minsome[3] G)
          all t:G | minsome[4] none}
        fact {minsome[3] F softno[1] G}
        soft[2] fact {true and false and (false or true)}
        soft[2] fact {true}
    ''',objectives=[dict(kind='retain-pairs',items=[['A','x0'],['L','x0']]),
                    dict(kind='retain-ports',items=[['L','L','x0'],['A','R','x0']])])
    z=evaluate(p,[('F',0),('Until',0,0)],2,{'A':2,'L':2},True)
    assert z['components']==[[3,1,1],[3,-1,0],[4,-1,0],[3,-1,1],[1,-1,0],
                            [2,1,1],[2,1,0],[2,1,1],[2,1,1],[0,-1,2],[5,1,2],[6,1,1]],z
    assert z['objective']==[1,2,0,0,3,0,2] and z['Ereach']==1
    assert not evaluate(p,[('G',0),('Until',0,0)],2,{'A':2,'L':2},True)['structural']
    print('paths, vacuity, raised counts, aliases, conditional contributions',z['components'])
    for i in range(32):
        for j in range(16):
            c=Circuit()
            x,y=(c.count4([1]*n) for n in (i,j))
            l,r=[(n+8)%16-8 for n in (i,j)]
            for op,ok in zip(['<','>','=','!=','<=','>='],[l<r,l>r,l==r,l!=r,l<=r,l>=r]):
                assert (c.compare(x,y,op)==1)==ok
    c=Circuit()
    a,b=[c.variable(t) for t in 'ab']
    for word in product([a,-a,b,1,-1],repeat=4):
        tests=[c.at_least(word,k) for k in range(6)]
        for u,v in product([0,1],repeat=2):
            bit=c.evaluate({k for k,z in zip([a,b],[u,v]) if z})
            count=sum({a:u,-a:1-u,b:v,1:1,-1:0}[w] for w in word)
            assert list(map(bit,tests))==[count>=k for k in range(6)]
    print('3072 signed comparisons, 15000 multiset threshold bits')

def orbit(n,j,i):
    seen=[]
    while i not in seen:
        seen.append(i)
        i=i+1 if i<n-1 else j
    return seen
def apply(w,x,j):
    for op in reversed(w):
        def val(i):
            if op=='Neg':return not x[i]
            if op=='X':return x[(i+1 if i+1<len(x) else j)]
            return (all if op=='G' else any)(x[t] for t in orbit(len(x),j,i))
        x=list(map(val,range(len(x))))
    return x
def time():
    counts=[0,0]
    for n in range(1,5):
        for j in range(n):
            vectors=list(product([False,True],repeat=n))
            def mask(z):return sum(1<<v for v in set(z))
            keys={(int(x[i]),mask(x[t] for t in orbit(n,j,i)),mask(x[j:]))
                  for x in vectors for i in range(n)}
            assert sorted(keys)==list(blocks.reachable_types([(n,j)]))
            for d in range(5):
                for w in product(['F','G','Neg'],repeat=d):
                    table=dict(zip(sorted(keys),blocks.profile_action(w,sorted(keys))))
                    c=Circuit()
                    xs=[c.variable(str(i)) for i in range(n)]
                    outputs=encoding.closed_time(c,w,xs,j)
                    for x in vectors:
                        bit=c.evaluate({z for z,b in zip(xs,x) if b})
                        expected=apply(w,list(x),j)
                        assert list(map(bit,outputs))==expected
                        for i,v in enumerate(expected):
                            key=(int(x[i]),mask(x[t] for t in orbit(n,j,i)),mask(x[j:]))
                            assert v==table[key]
                            counts[0]+=1
            for w in product(['F','X','Neg'],repeat=3):
                actual=blocks.action(w,[(n,j)])
                assert actual==tuple(''.join(str(int(b)) for b in apply(w,list(x),j)) for x in vectors)
                counts[1]+=len(vectors)*n
    assert blocks.action(('X','F'),[(1,0),(9,2)])==('literal',('X','F'))
    print('all-position orbit comparisons (profile, X vocabulary)',counts)

def graph_set(m):
    # Independent primitive product. At each occupied slot choose one ordered
    # tuple. All AP bits are constant on each signed example. Thus BOTH F
    # and U return the correct root bit, by induction for every legal graph.
    rows=set()
    for size in range(1,m+2):
        alphabet=[[('F',(k,)) for k in range(i)]+[('Until',t) for t in product(range(i),repeat=2)]
                  for i in range(1,size)]
        for nodes in product(*alphabet):
            for root in range(size):
                reach={root}
                for v in reversed(range(1,size)):
                    if v in reach:reach.update(nodes[v-1][1])
                k=sum(i in reach and len(ys)==2 for i,(_,ys) in enumerate(nodes,1))
                e=sum(len(set(ys)) for _,ys in nodes)
                if not e: continue
                gains=(sum(i in reach and op=='Until' for i,(op,_) in enumerate(nodes,1)),-e)
                rows.add((nodes,root,k,gains))
    return rows
def assignments(engine,m,rows):
    # The score counts reachable binaries. The implicit goal accounts for Z.
    p=problem('fact {softno[2] (none & F)} soft[1] fact {some (Until & subNodes[root])}',m,'F,U')
    a=domain.allocate(p,m+1)
    o=config(engine=engine)
    plan=blocks.analyze(p,a,o) if engine=='macro' else None
    book=blocks.catalog(p,plan) if plan else None
    z=encoding.construct(p,a,o,plan,book)
    inputs=list(z.c.inputs.values())
    expected={(n,r,k,(0,int(k>0),v[1])) for n,r,k,v in rows}
    # Generate query bits after the facts. Evaluate on every surviving assignment.
    nf=len(z.c.facts)
    queries=[]
    for b in range(m+1):
        for kind,locks,threshold,prior in [
                ('FEASIBLE',[],None,None),('LEVEL',[0],1,None),
                ('LEVEL',[0,1],-1,None),('DELTA',[],None,[0,0,-1])]:
            q=dict(kind=kind,b=b,locks=locks,threshold=threshold,incumbent=prior,after=0 if prior else None)
            z.request(q)
            queries.append((q,[v for _,v in z.c.facts[nf:]]))
            del z.c.facts[nf:]  # base enumeration, each removed predicate is checked below
    got=set()
    hits=Counter()
    for mask in range(1<<len(inputs)):
        selected={x for j,x in enumerate(inputs) if mask>>j&1}
        try: bit=z.c.evaluate(selected)
        except ValueError as ex:
            assert ex.args[0][0]=='unsatisfied decision'
            continue
        g,v=encoding.recover(z,a,selected)
        root=g['root']
        nodes=tuple((op,tuple(args)) for op,args in g['nodes'][1:])
        k=sum(bit(x) for x in z.k)
        gains=tuple(v['gains'])
        got.add((nodes,root,k,gains))
        for i,(q,terms) in enumerate(queries):
            prefix=tuple(q['locks'])
            ok=k<=q['b'] and prefix==gains[:len(prefix)]
            if q['kind']=='LEVEL':ok &= gains[len(prefix)]>=q['threshold']
            if q['kind']=='DELTA':ok &= k>0 and gains>tuple(q['incumbent'])
            assert all(map(bit,terms))==ok
            hits[i]+=int(ok)
    assert expected==got,(expected-got,got-expected)
    print(engine,m,'assignments',1<<len(inputs),'graphs',len(got),'hits',[hits[i] for i in range(len(queries))])
if __name__=='__main__':
    fixed()
    time()
    for slots in (1,2):
        rows=graph_set(slots)
        for engine in (['macro','atlas-b','smt'] if slots==1 else ['macro','atlas-b']):
            assignments(engine,slots,rows)
