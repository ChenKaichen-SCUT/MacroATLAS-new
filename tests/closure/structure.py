"""Discriminating rule and alpha-equivalence tests. In-process, no backend."""
from pathlib import Path
import copy,json,sys
from release import active_bounds,domain,encoding,frontend,rectangles
from audit5 import source,model,inference
from independent import universe,encode,inputs,raw

def check(p,mde=None):
    a=domain.allocate(p)
    bd=domain.bound(p,a)
    inference.replay(p,a,json.loads(raw(bd)),model.same)
    f=active_bounds.derive(p,a,bd)
    stats,graphs=universe(p)
    if mde:
        assert not bd["conflict"] and tuple(bd[k] for k in "MDE")==mde,(mde,bd)
    for graph,z,g,m,ok in graphs:
        if z["structural"]:
            vals=dict(L=z["APused"],M=m,D=z["Eall"]-m,E=z["Eall"],U=m-z["binaryAll"],B=z["binaryAll"])
            assert not bd["conflict"] and all(bd[k]<=v for k,v in vals.items()),(graph,bd)
            assert all(v<=sum(lab==op or op=="Literal" and not xs for lab,xs in graph["nodes"])
                       for op,v in bd["labels"].items())
        if ok:
            assert all(v is None or g[i]<=v for i,v in enumerate(active_bounds.optimistic(f,z["Eall"])))
    for m in range(a["effective"]-p["n"]+1):
        pr=encoding.construct(p,a,p["n"]+m)
        keys=list(inputs(p,m))
        assert list(pr.c.inputs)==keys
        for graph,z,g,size,ok in graphs:
            if size>m:continue
            word=encode(p,graph,keys)
            try:bit=pr.c.evaluate(num for i,num in enumerate(pr.c.inputs.values()) if word>>i&1)
            except ValueError as err:
                assert not ok and "unsatisfied decision" in str(err)
            else:
                assert ok
                decoded,data=encoding.recover(pr,a,bit)
                assert decoded==graph and data["gains"]==g
                assert all(z[k]==v for k,v in data.items() if k!="gains")
    return stats,graphs,bd

def variants():
    total=0
    def case(program,expected=None,ops="F,G",n=1,m=2,pos="1",neg="0",obj=None):
        nonlocal total
        total+=1
        if "fact" not in program: program="fact { "+program+" }"
        data=f"{pos}---{neg}---{ops}---[{m}]------{program}".encode()
        env=json.dumps(dict(schema=1,B=n+m,trace="c",**(obj or {}))).encode()
        p=frontend.compile_bytes(env,data)
        assert p==source.read_bytes(env,data)
        return check(p,expected)
    def image(res,permutation=lambda g:g):
        return {raw([permutation(x),z["structural"],z["samples"],g,m,z["directions"]]) for x,z,g,m,ok in res[1]}
    group=[]
    for formula in ["not not some F","none != F","not (none = F)","not (not (not (no F)))",
                    "((not (no F)))","some G implies not (no F)","all v:G | not (no F)",
                    "(some F or (not (no F)))","(some G implies none != F else some F)"]:
        res=case("root in G ("+formula+")",(2,0,2))
        group.append(res)
    assert all(image(x)==image(group[0]) for x in group)
    for s in ["not (root.l in root.r)","not (root.l = root.r)","root.r not in root.l",
              "none = (root.r & root.l)","not ((root.l & root.r) != none)"]:
        res=case("root in And ("+s+")",(1,1,2),"&",2,1,"1,1","0,0")
        assert res[0][-1]["objective"]==[2]
    for s in ["not (some x:F | false)","not one F","all u:F | some F","F in DAGNode",
              "root.l.r in F","(some F implies some G)","not (root != root)"]:
        res=case("root in G ("+s+")",(1,0,1))
        assert res[0][1]["feasible"]
    for guard,sep in [("",0),("no (root.l.l & root.l.r)",1),
                      ("all t:(Literal-Literal) | no (root.l.r & root.l.l)",0)]:
        res=case("root in G root.l in Imply root.l.r in F "+guard,(3,sep,3+sep),"G,->,F",1,3,"1","")
        assert res[0][-1]["objective"]==[3+sep]
    named=[]
    for name,fn,var,bit,pos in [("aa","walk","y","x0","1,0"),("bb","via","root","x1","0,1")]:
        obj=dict(optional={"handle":"G"},objectives=[dict(kind="retain-ports",items=[[name,"C",bit]]),
            dict(kind="retain-pairs",items=[[name,bit],["handle",bit]])])
        code=(f"one sig {name} extends F {{}} pred {fn}[z:DAGNode] {{ all {var}:z | {var}.l={bit} }} "
              f"fact {{ root={name} {fn}[root] }}")
        named.append(case(code,None,"F,G",2,2,pos,"0,0",obj))
    def swap(g):
        g=copy.deepcopy(g)
        g["names"]["aa"]=g["names"].pop("bb")
        def rename(k):return 1-k if k in (0,1) else k
        for node in g["nodes"]:node[1]=list(map(rename,node[1]))
        g["root"]=rename(g["root"])
        return g
    assert image(named[0])==image(named[1],swap)
    extra=case("one sig aa,bb extends F {} { this.l in Literal } fact {root=aa}",(2,0,2))
    assert extra[0][-1]["feasible"]
    for goal in ("softno none","some F implies maxsome F","all z:F | minsome F"):
        assert case("root in G "+goal)[0][1]["feasible"]
    for goal in ("maxsome","minsome"):
        assert not case("root in G "+goal+" none")[0][-1]["feasible"]
    soft=case("fact {root in G} soft[2] fact { some F and some F }")
    assert soft[0][-1]["gains"]==[2,-2]
    eq=[]
    for code in ["fact {root in G some F}", "fact {some F} fact {root in G}",
                 "fact {some F and (root in (G & DAGNode))}"]:
        eq.append(case(code,(2,0,2),pos="1;1;1::0",neg="0::0"))
    assert all(image(r)==image(group[0]) for r in eq)
    # Exceed tuple work without an enormous grounding. Policy is unchanged.
    body=" ".join(f"(all v{i}:DAGNode | v{i} in DAGNode)" for i in range(102))
    trunc=case("root in G "+body,m=1)
    assert trunc[0][-1]["feasible"] and any("work limit" in x for x in trunc[-1]["unknown"])
    nested=case("fun down[v:DAGNode]:set DAGNode { {x:v | x in G} } fact {root in G some down[down[root]]}")
    assert nested[0][1]["feasible"]
    return total

def run(kit):
    for path in sorted((kit/"examples").glob("*.trace")):
        p=frontend.load(path)[2]
        q=int(path.stem[1:])
        want=None
        if path.stem.startswith("N"):want=(2,0,2) if q<5 else (1,1,2) if q<8 else (1,0,1)
        stats,_,bd=check(p,want)
        print(path.stem,[bd.get(x) for x in "MDE"],stats[-1]["feasible"],stats[-1]["gains"])
    print("variants",variants())
if __name__=="__main__":run(Path(sys.argv[1]))
