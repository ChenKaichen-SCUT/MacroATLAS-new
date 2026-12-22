"""Independent witnesses and assignment sets on deliberately tiny finite domains."""
from itertools import product
from collections import Counter
from pathlib import Path
import sys, json
from release import domain,frontend,encoding
from release import active_bounds
from release.gates import Circuit
from audit5.source import read_bytes,verify_graph

def problem(code,q=3,ops='F,G,U',**kw):
    raw=json.dumps(dict(schema=1,trace='p',B=1+q,**kw)).encode()
    data=f'1::0---0::0---{ops}---[{q}]------{code}'.encode()
    p=frontend.compile_bytes(raw,data)
    assert p==read_bytes(raw,data)
    return p

def evaluate(p,tail=(),root=0,names=None):
    a=domain.allocate(p)
    g=dict(nodes=[['x0',[]]]+[[o,list(args)] for o,*args in tail],root=root,names=names or {})
    x=domain.verify(p,a,g,diagnostic=True)
    y=verify_graph(p,p['B'],g)
    assert all(x[k]==v for k,v in y.items())
    return x

def fixed():
    for t,v in [('all v:F | v in F and some G',True),
                ('(all v:F | v in F) and some G',False),
                ('all v:F | v in F some G',False)]:
        assert evaluate(problem('fact {'+t+'}'),[('Until',0,0)])['structural']==v
    body='childrenAndSelfOf[root.l]'
    holes='(childrenAndSelfOf[root.l.l]+childrenAndSelfOf[root.l.r.l])'
    for x,y in [(body,holes),(holes,body),(body,body),(holes,holes)]:
        p=problem('fact {all a:'+x+' | some '+y+' and root in G}')
        bd=domain.bound(p,domain.allocate(p))
        assert evaluate(p,[('F',0)])['structural'] and bd['labels']['G']==0 and not any(x['rule']=='R06' for x in bd['facts']) and not bd['conflict']
    p=problem('fact {all a:'+body+' | some '+holes+'} fact {all a:'+holes+' | some '+body+'}')
    assert evaluate(p,[('F',0)])['structural'] and not evaluate(p,[('G',0)],1)['structural']
    for n,test in enumerate(['root in F','root=F']):
        p=problem('fact {'+test+'}')
        assert evaluate(p,[('F',0)],1)['structural']
        v=evaluate(p,[('F',0),('F',1)],1)
        assert v['structural']==(n==0) and v['mask']==[True,True,False]
    p=problem('fact {#*l=6 #^l=3 #iden=3 ancestorsOf[x0]=F+G some (G->root & l)}')
    # Parenthesize product under intersection. Product binds tighter than &.
    assert evaluate(p,[('F',0),('G',1)],1)['structural']
    p=problem('one sig A,B extends F {} fact {root=A}',0)
    a=domain.allocate(p)
    assert a['effective']==3 and a['signatures']['F']['cap']==2
    assert evaluate(p,[('F',0),('F',0)],1,dict(A=1,B=2))['structural']
    p=problem('one sig A extends F {} one sig B,C extends A {} fact {root=A}',1)
    assert domain.allocate(p)['impossible']
    p=problem('''one sig A extends Until {} one sig L extends A {}
        fact {root=A (no G => maxsome[3] F else minsome[3] G)
          all t:G | minsome[4] none}
        fact {minsome[3] F softno[1] G}
        soft[2] fact {true and false and (false or true)}
        soft[2] fact {true}
    ''',objectives=[dict(kind='retain-pairs',items=[['A','x0'],['L','x0']]),
                    dict(kind='retain-ports',items=[['L','L','x0'],['A','R','x0']])])
    z=evaluate(p,[('F',0),('Until',0,0)],2,{'A':2,'L':2})
    assert z['components']==[[3,1,1],[3,-1,0],[4,-1,0],[3,-1,1],[1,-1,0],
                            [2,1,1],[2,1,0],[2,1,1],[2,1,1],[0,-1,2],[5,1,2],[6,1,1]],z
    assert z['objective']==[1,2,0,0,3,0,2] and z['Ereach']==1
    assert not evaluate(p,[('G',0),('Until',0,0)],2,{'A':2,'L':2})['structural']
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

def temporal():
    def strong(x,y,j):
        answer=[]
        for i in range(len(x)):
            found=False
            for k in orbit(len(x),j,i):
                if y[k]:
                    found=True
                    break
                if not x[k]:break
            answer.append(found)
        return answer

    checked=0
    for n in range(1,6):
        for j in range(n):
            c=Circuit()
            a,b=[[c.variable(f"{op}{i}") for i in range(n)] for op in "ab"]
            u=encoding.operation(c,"Until",a,b,j)
            step=encoding.operation(c,"X",u,[],j)
            nested=encoding.operation(c,"Until",u,step,j)
            unary=[encoding.operation(c,op,a,[],j) for op in ["F","G"]]
            for x,y in product(product([False,True],repeat=n),repeat=2):
                bit=c.evaluate({i for i,v in zip(a+b,x+y) if v})
                want=strong(x,y,j)
                shifted=apply(["X"],want,j)
                assert list(map(bit,u))==domain.pulse("Until",list(x),list(y),j)==want
                assert list(map(bit,step))==shifted
                assert list(map(bit,nested))==strong(want,shifted,j)
                for op,literals in zip(["F","G"],unary):
                    assert list(map(bit,literals))==apply([op],list(x),j)
                checked+=n
    print(checked,"lasso positions per operation including nested and shared U")

def extras():
    for text,ok in [("! (#F = 0)",True),("not #F = 0",True),("no (none & l)",True),
                    ("none = (r & l)",True),("none = (F + none)",False),
                    ("no (none <: l)",True),("no (l :> none)",True)]:
        assert evaluate(problem("fact {"+text+"}"),[("F",0)])["structural"]==ok
    p=problem("fact { all q:G | no (l & r) } fact { root in Until }")
    a=domain.allocate(p)
    f=active_bounds.derive(p,a,domain.bound(p,a))
    assert f["D"]==0 and f["E"]==1
    assert evaluate(p,[("Until",0,0)],1)["structural"]
    assert not evaluate(p,[("Until",0,0),("G",0)],1)["structural"]
    p=problem("fact { root = x0 }",optional={"A":"F"},objectives=[dict(kind="retain-pairs",items=[["A","x0"]])])
    for i in (None,1):
        z=evaluate(p,[("F",0)],0,dict(A=i))
        assert z["objective"]==[0,1]
    for vector,score,want in [([None,-9],[0,0],False),([1,None],[2,0],True),
                              ([1,None],[1,0],False),([-1],[-1],True),([2,-9],[1,0],False)]:
        assert active_bounds.excludes(vector,score)==want
    for invalid in ("fact { true = !G }","fact { F = l }","fact { one ~F }",
                    "one sig A extends A {}","one sig root extends G {}"):
        try: problem(invalid)
        except (ValueError,AssertionError) as err: assert isinstance(err,frontend.Rejected)
        else: raise AssertionError(invalid)
    print("negation, none, optional, invalid types, unknown ceilings and guarded distinctness")

if __name__=="__main__":
    fixed()
    extras()
    temporal()
