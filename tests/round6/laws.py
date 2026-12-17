"""Distinguishing source/graph laws. No learning tasks or solver calls."""
import csv
import hashlib
import json
from itertools import product
from pathlib import Path
import sys

from audit5.model import reference_types, reference_action
from audit5.source import read_bytes, verify_graph, Invalid, samples
from release import frontend, domain, blocks, encoding
from release.gates import Circuit
from release.search import config, capacity, layout, MissingDecision

kit=Path(sys.argv[1])
if not __debug__: raise RuntimeError("enable assertions")


def parse(expr, alphabet="F,G,!,U", q=5, *, bad=False, **options):
    payload=("1::0---0::0---"+alphabet+f"---[{q}]------"+expr).encode()
    request=json.dumps(dict(schema=1,trace="x.trace",B=1+q,**options)).encode()
    answers=[]
    for fn,error in ((frontend.compile_bytes,frontend.Rejected),(read_bytes,Invalid)):
        try: answers.append(fn(request,payload))
        except error:
            if not bad: raise
            answers.append(None)
    assert answers[0]==answers[1] and (answers[0] is None)==bad,expr
    return answers[0]


def graph(p,nodes,names=None,root=None):
    g=dict(nodes=[["x0",[]]]+[[a,list(b)] for a,*b in nodes],
           names=names or {},root=len(nodes) if root is None else root)
    actual=verify_graph(p,p["B"],g)
    checked=domain.verify(p,domain.allocate(p,p["B"]),g,"atlas-release",True,True)
    assert all(checked[k]==v for k,v in actual.items()),(checked,actual)
    return actual


def chain(word):
    return [(o,i) for i,o in enumerate(reversed(word))]


def directory(p,width="enhanced",**options):
    a=domain.allocate(p,p["B"])
    o=config(blockWidth=width,**options)
    plan=blocks.analyze(p,a,o)
    return plan,blocks.catalog(p,plan)


def empty():
    pred="pred ok[e:DAGNode->DAGNode] {no e} "
    for body in ("ok[none]","ok[none->none]","no (some F => none else l)",
                 "ok[true => none+none else none]","ok[~none]","ok[none :> F]",
                 "ok[none <: none]","*none = iden","(none+none) = l-l"):
        p=parse(pred+"fact {"+body+"}")
        assert graph(p,[("F",0)])["structural"],body
    p=parse(pred+"fun emp[]:DAGNode->DAGNode {none} fact {ok[emp[]]}")
    assert graph(p,[("F",0)])["structural"]
    for code in ("ok[F]","no (some F => none else true)","none = 1",
                 "ok[none->none->none]", "true => ok[F]", "no (x0.x0)"):
        parse(pred+"fact {"+code+"}",bad=True)
    parse("pred unused[e:DAGNode] {no (true => e else l)} fact {some F}",bad=True)
    p=parse("one sig A extends F {} {this.l=x0 and l=x0} "+
            "pred ok[root:DAGNode] {root=x0} fact {all root:F {ok[root.l] all root:none | no root}}")
    assert graph(p,[("F",0)],{"A":1})["structural"]
    p=parse("""fact {all v:Literal | (some v => maxsome[2] v else minsome F)}
               soft[2] fact {some F and (no G or false)}
               fact {all x:none | maxsome[3] F}""")
    g=graph(p,[("F",0)])
    assert g["structural"] and g["objective"]==[0,3,1],g
    for bad in ("true => typo","all root:none | bad=root","one bad:univ | true"):
        parse("fact {"+bad+"}",bad=True)
    print("none contexts, invalid dead code, shadowing, signature ports, vacuous and activated scores OK")


def endpoints():
    code=("one sig A extends Until {} one sig L extends A {} one sig R extends L {} "
          "one sig B extends F {} one sig C extends B {} fact { root=A }")
    names=dict(A=2,L=2,R=2,B=1,C=1,O=None)
    pairs=[["A","B"],["L","C"],["R","B"],["O","x0"],["A","O"]]
    ports=[["A","L","B"],["L","L","C"],["R","R","B"],["O","C","x0"]]
    goals=[dict(kind="retain-pairs",items=pairs),dict(kind="retain-ports",items=ports)]
    for repeat in (1,3):
        p=parse(code,objectives=goals+[dict(kind="retain-pairs",items=pairs*repeat)],optional={"O":"G"})
        v=graph(p,[("F",0),("Until",1,1)],names)
        assert v["objective"]==[1,2,1,2] and v["Eall"]==2
    parse(code,objectives=[dict(kind="retain-ports",items=ports+[["R","L","x0"]])],
          optional={"O":"G"},bad=True)
    print("resolved aliases at both ends, absent handles, L/R/C names, equal children, independent ranks OK")


def coordinates():
    cases=[
        ("root=F",("F","G"),("F","F"),3),
        ("root in F",("F","F"),("G","F"),2),
        ("all u:Neg | u.l in Literal",("F","Neg"),("Neg","F"),4),
        ("#F=2",("F","F","G"),("F","G","G"),3)]
    for expr,w,v,index in cases:
        p=parse("fact {"+expr+"}")
        plan,book=directory(p)
        a,b=graph(p,chain(w)),graph(p,chain(v))
        assert a["structural"] and not b["structural"] and a["samples"]==b["samples"]
        entries={r["word"]:r for r in book["records"]}
        assert entries[w]["representative"]!=entries[v]["representative"]
        # Delete only the disputed coordinate. All other observations and
        # the complete action on the sampled shape now coincide.
        def without(z):
            obs=entries[z]["observations"]
            return obs[:index]+obs[index+1:],reference_action(z,plan["types"])
        assert without(w)==without(v)
        print("indispensable",expr,w,v,index)
    p=parse("""pred checkG[x:DAGNode] { x in G }
             fact { all F:Literal | F in Literal }
             soft fact {false => (root in F and checkG[F])}
             fact {all root:Literal | no (Neg & subNodes[root])}""")
    plan,_=directory(p)
    assert plan["positional"]==["F","G","Neg"] and plan["headTests"]==["F"]
    assert len(plan["explicitTokens"])==3
    # Equal action at the head alone would be insufficient with parents.
    types=reference_types([(4,2)])
    assert len(types)==8 and reference_action(("F","F"),types)!=reference_action(("G","F"),types)
    for k in (1,2,3,4):
        p=parse("fact {some Literal}",q=6)
        plan,book=directory(p,str(k))
        lookup={r["word"]:r["representative"] for r in book["records"]}
        for word in product(("F","G"),repeat=6):
            placed=[lookup[word[i:i+k]] for i in range(0,6,k)]
            v=sum(placed,())
            assert len(v)==6 and graph(p,chain(word))==graph(p,chain(v))
    print("all four widths preserve every length-six binary-alphabet chain on singleton rings")


def joint():
    p=parse("fact {root in Until and #childrenAndSelfOf[root]=6}",q=5)
    plan,book=directory(p,"2")
    same={r["word"]:r["representative"] for r in book["records"]}
    def join(a,b):
        return chain(a)+[(o,i+2 if i else 0) for i,o in enumerate(reversed(b))]+[("Until",2,4)]
    left,right=("G","F"),("G","G")
    assert same[left]!=left and same[right]!=right
    rows=[graph(p,join(a,b)) for a in (left,same[left]) for b in (right,same[right])]
    # The two blocks share x0. Until contributes one ordered pair per distinct child.
    assert len({json.dumps(x,sort_keys=True) for x in rows})==1 and all(rows[0]["samples"])
    assert rows[0]["structural"] and rows[0]["Eall"]==6
    # Force particular selections. Check actual assertions on input assignments.
    for src,edges,root,mask in [
            ("cross",[("F",0),("F",1),("G",1)],2,[True,True,True,False]),
            ("roles",[("F",0),("F",1),("Until",2,2)],3,[True]*4)]:
        p=parse("fact {some Literal}",q=3)
        a=domain.allocate(p,4)
        o=config(blockWidth="2",firstQuotient="off",sampleQuotient="off")
        plan=blocks.analyze(p,a,o)
        book=blocks.catalog(p,plan)
        assert graph(p,edges,root=root)["mask"]==mask
        for hidden in (False,True):
            m=encoding.construct(p,a,o,plan,book)
            inp=m.c.inputs
            selected=[f"root/{root}"]
            for i,(op,*kids) in enumerate(edges,1):
                if hidden and i==2:
                    selected+=["block/2/F,F"]
                    continue
                if not hidden or i!=1: selected+=[f"block/{i}/{op}"]
                selected.extend(f"port/{i}/{role}/{u}" for role,u in zip("lr",kids))
            try: m.c.evaluate({inp[k] for k in selected})
            except ValueError as err:
                assert hidden and err.args[0][1] in ("block/2/F,F/private","address/3/l/1"),err
            else: assert not hidden
        print(src,"protected")
    print("two independently replaceable blocks sharing an atom under strong Until OK")


def temporal():
    for a,b in product((False,True),repeat=2):
        assert domain.pulse("Until",[a],[b],0)==[b]
    checks=0
    for n in range(1,5):
        for j in range(n):
            c=Circuit()
            xs,ys=([c.variable(s+str(i)) for i in range(n)] for s in "lr")
            result=encoding.operation(c,"Until",xs,ys,j)
            for x,y in product(product((False,True),repeat=n),repeat=2):
                xx,yy=list(x),list(y)
                b=c.evaluate({i for i,t in zip(xs+ys,xx+yy) if t})
                def explicit(start):
                    visited=set()
                    while start not in visited:
                        visited.add(start)
                        if y[start]: return True
                        if not x[start]: break
                        start=start+1 if start+1<n else j
                    return False
                actual=list(map(b,result))
                assert actual==domain.pulse("Until",xx,yy,j)==list(map(explicit,range(n)))
                checks+=n
    print("ordered Until position checks",checks)
    g=[["x0",[]],["x1",[]],["Until",[0,1]],["Until",[1,2]],["X",[3]]]
    raw=[[True,2,["01","10","01","10","01","10"]],[False,1,["00","11","11"]]]
    short=domain.normalize(raw)
    assert short==[[True,0,["01","10"]],[False,1,["00","11"]]]
    for i in range(len(g)):
        assert samples(dict(traces=raw),g,i)==samples(dict(traces=short),g,i)
    for (_,j,x),(_,k,y) in zip(raw,short):
        def table(v,start):
            a,b=([row[i]=="1" for row in v] for i in (0,1))
            u=domain.pulse("Until",a,b,start)
            w=domain.pulse("Until",b,u,start)
            return [a,b,u,w,domain.pulse("X",w,None,start)]
        for a,b in zip(table(x,j),table(y,k)):
            assert a==[b[t if t<k else k+(t-k)%(len(b)-k)] for t in range(len(x))]
    assert blocks.action(("X",),[(9,0)])[0]=="literal"
    assert blocks.action(("X",),[(3,0)])!=blocks.action((),[(3,0)])
    assert [domain.pulse("X",list(s),None,0)[0] for s in ("001","011")]==["0","1"]
    print("normalization, nested U and X all-position transport OK")


def widths():
    rows=[]
    for case in ("Ring","Prefix","Guard"):
        p=frontend.load(kit/"cases"/(case+".json"))[2]
        a=domain.allocate(p,p["B"])
        for w in ("1","2","3"):
            for circuit in ("classic","profile"):
                opt=config(search="guided",blockWidth=w,timeCircuit=circuit)
                plan=blocks.analyze(p,a,opt)
                book=blocks.catalog(p,plan)
                m=encoding.construct(p,a,opt,plan,book)
                m.request(dict(kind="FEASIBLE",b=0,locks=[],threshold=None,after=None,incumbent=None))
                raw=m.c.alloy().encode()
                rows.append([case,w,circuit,book["raw"],book["globalCount"],book["allEightCount"],
                             book["sampleCount"],len(m.c.inputs),len(raw),hashlib.sha256(raw).hexdigest()])
            assert rows[-1][3:]==rows[-2][3:]
    writer=csv.writer(sys.stdout,lineterminator="\n")
    writer.writerow(("case","width","timeCircuit","raw","first","all8","remaining","inputs","bytes","sha256"))
    writer.writerows(rows)


def more():
    # CR, LF and supplementary characters count differently in the three coordinate systems.
    t=("1,0;0;1,1,0::3\r\n---\r\n0,1::0---F,G---[2]------/* \U0001f4cd */\r\n"
       "fact {root in F or root in G}").encode()
    raw=json.dumps(dict(schema=1,B=4,trace="t")).encode()
    p=frontend.compile_bytes(raw,t)
    assert p==read_bytes(raw,t) and p["traces"][0]==[True,2,["10","00","11"]]
    start=p["spans"][0]
    assert start[0]==t.index(b"fact") and start[4]==start[2]+1
    for data in [b'{"schema":1,"B":4,"B":4,"trace":"t"}',raw+b"{}",raw.replace(b"4",b"true")]:
        for fn in (frontend.compile_bytes,read_bytes):
            try: fn(data,t)
            except (frontend.Rejected,Invalid,json.JSONDecodeError) as err:
                why=str(err)
                assert ("duplicate" in why if data.startswith(b'{"schema":1') else
                        "Extra data" in why if data.endswith(b"{}") else
                        why in ("schema","envelope")),why
            else: raise AssertionError("ambiguous JSON")
    for budget in ("[1"+"0"*4096+"]","4097"):
        try: frontend.split(t.replace(b"[2]",budget.encode()))
        except OverflowError: pass
        else: raise AssertionError("capacity")
    p=parse("one sig A,B extends F {} {this.l=x0} fact {root in A}")
    assert len([k for k in p["bindings"] if k.startswith("this/")])==2
    assert graph(p,[("F",0),("F",0)],{"A":1,"B":2},1)["structural"]
    assert not graph(p,[("F",0),("F",1)],{"A":1,"B":2},1)["structural"]
    p=parse("fact {root=F}",q=17)
    assert not graph(p,[("F",0)]*17,root=1)["structural"]
    assert graph(parse("fact {#F=1}",q=17),[("F",0)]*17,root=1)["structural"]
    p=parse("""pred seen[F:DAGNode] { F=x0 and root in Until }
            fact {all root:Literal {seen[root]}
                  all disj a,b:F, v:a.l {v=b.l}
                  #{u:Literal | some v:F | v.l=u}=1
                  F.l=Literal and no childrenOf[none] and ancestorsOf[x0]=F+Until
                  (true => (false => false else true) else false)
                  !(no F or some G)
                  maxsome[2] F minsome[2] (root.l+root.r)}
            soft[2] fact {some F and some F}""")
    v=graph(p,[("F",0),("F",0),("Until",1,2)])
    assert v["structural"] and v["objective"]==[2,4],v
    p=parse("one sig A extends F {} one sig B extends A {} fact {root in A root=B}")
    bd=domain.bound(p,domain.allocate(p,2),"atlas-release",True)
    assert not bd["conflict"] and bd["Uall"]==1
    guarded=parse("fact {false => root in Until} soft fact {root in F} fact {root in G}")
    b=domain.bound(guarded,domain.allocate(guarded,4),"atlas-release",True)
    assert not b["conflict"] and not b["D"] and b["U"]==1
    p=parse("fact { root in F root in G }")
    assert domain.bound(p,domain.allocate(p,3),"atlas-release",True)["conflict"]
    print("bytes, scope facts, multiple owners, wrapped equality, disjoint dependent groups, joins and mixed ranks OK")


def storage():
    p=dict(n=3,ops=["Until","F"])
    a=dict(request=2050,effective=2050)
    assert layout(p,a,"macro")["portInputs"]==4200444
    try: capacity(p,a,"macro")
    except MissingDecision as err:
        assert err.status=="CAPACITY" and "4200444" in str(err)
    else: raise AssertionError("preflight")
    print("B=2050 arithmetic only, 4200444 port inputs, CAPACITY before allocation")


if __name__=="__main__":
    empty()
    endpoints()
    coordinates()
    joint()
    temporal()
    more()
    storage()
    widths()
