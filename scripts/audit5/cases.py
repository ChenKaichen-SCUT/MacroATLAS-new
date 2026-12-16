"""Constrained test streams. No benchmark readers and no imported target answers."""
from itertools import product
import json
from pathlib import Path
import random
from .model import ROOT, same, read
from .source import check, read as parse, Invalid, enumerate_graphs, verify_graph, gains, sha
from .events import event_tests
from release import frontend,domain


def emit(dst):
    dst.mkdir()
    cases={}
    def put(k,code,op="F,G",q=2,lines="1::0\n---\n0::0",*,n=1,target="",status="decide",**kw):
        trace=dst/(k+".trace")
        trace.write_bytes((lines+f"\n---\n{op}\n---\n[{q}]\n---\n{target}\n---\n"+code+"\n").encode())
        request=dst/(k+".json")
        request.write_text(json.dumps(dict(schema=1,trace=trace.name,B=n+q,**kw))+"\n")
        cases[k]=status
        return trace
    for name in sorted((ROOT/"spec/round5/baseline/edge").glob("*.trace")):
        data=name.read_text().split("---",5)
        put("raw-"+name.stem,data[5],data[2].strip(),1,"---".join(data[:2]).strip(),
            status="INVALID_INPUT" if name.stem in ("varand","varor","varsome") else "decide")
    for req in event_tests(dst):
        cases[req.stem]="decide"
    for k,body in enumerate([
        "one F not (root in G)", "one F && !(root in G)", "one F /* --- */ and not root in G",
        "all root:F | (some root:G | root in G) or root.l in Literal",
        "all x0:F { x0 in F } all x0:G { x0 in G }",
        "some g:G | all g:g.l | some g", "no F => root in G else root in F",
        "some G iff no F","(root in F) <=> (some F)",
        "(all g:G | all x:g.l & F | no x and root in F) and root=x0",
        "all f:F | minsome[3] (f.l & G)",
        "root in G => maxsome[1] F else softno[2] G",
        "all a:F,b:a.l | b in Literal+G",
        "some disj a,b:F | a->b in l",
        "no a:F | one b:F | b in a.^(l+r)",
        "one f:F | lone g:G | g in f.~l",
        "some (F <: l :> Literal) and no (G & root)",
        "some {a,b:DAGNode | a->b in l and b in G}",
        "some ({a:F | some a.~l} & root.*l)",
        "some (root.^(l+r) & G) and (F - G) = F",
        "no ^(l+r) & iden", "some (G & ancestorsOf[x0])",
        "some F and #F >= 65537 and #F < 7",
        "#F >= 100000000000000000000000000000000000001",
        "some F && #F > 8 && #F =< 2 && #F != 7",
        "some (root in F => G else F)","all f:F | (some f.l => maxsome f.l)",
        "no G => no F", "root in F root in G",
        "maxsome[1] F maxsome[1] F minsome[1] G",
        "maxsome[1] (F+F+F) minsome[1] G",
        "minsome[1] G maxsome[1] (F+F+F)",
        "maxsome G softno F", "maxsome[0] G softno[0] F",
        "some G softno (F-G)", "minsome (F-G)", "maxsome (F-G)",
        "some F softno[1] none", "root=x0 lone F", "no F no G",
        "some F && (#F >= 2 implies some G)",
        "all f:F | all g:f.l & G | minsome (g.l & Literal)",
        "all f:F | (some f.l => maxsome (f.l & Literal) else minsome G)",
        "all disj a,b:DAGNode | (a->b in l) implies no (b->a & l)",
        "some root.l + root.r", "no (root.(l+r) & G)",
        "no G && (#F >= 2 => #F != 3)", "one (G+F) and some x0",
        "all n:DAGNode | n in F or n not in F",
        "all n:F | (some n.l & F) or (no n.l & G)"
    ]):
        put(f"ast-{k:02}", "fact { "+body+" }")
    put("equality","fact { root = F #subNodes[root] = 3 }")
    put("neq","fact {root in G root != G #subNodes[root]=3}")
    put("eq-guard","fact {root in F #subNodes[root]=3 root=F implies some G} soft[2] fact { root=F }")
    put("eq-outside","one sig A extends F {} fact {root=F A not in subNodes[root]}")
    put("macro","fact { #DAGNode = 5 root in F #childrenAndSelfOf[root] = 5 }",q=4)
    put("frequency","fact { #DAGNode = 5 #F=3 root in F #childrenAndSelfOf[root]=5 }",q=4)
    put("adjacency","fact { #DAGNode = 5 #F=3 root in F root.l in F #childrenAndSelfOf[root]=5 }",q=4)
    put("hybrid","one sig G0 extends G {} fact { G0 not in childrenAndSelfOf[root] #childrenAndSelfOf[root] = 4 G0.l = root.l.l }",q=4)
    put("alias","one sig GG extends G {} one sig Kid extends GG {} fact {root=Kid}",q=1)
    put("siblings","one sig GG extends G {} one sig B,C extends GG {} fact {some G}",q=1)
    put("optional","fact {root in F}",optional={"G0":"G"},objectives=[dict(kind="max-count",op="F")])
    put("named","one sig G0 extends G {} fact {root in F}",objectives=[dict(kind="max-count",op="F")])
    put("isolate","fact { root=x0 }","&,F",1,"1,0,0,0::0\n---\n0,0,0,0::0",n=4)
    put("multi-owner","one sig A,B extends F {} { maxsome[1] this.l } fact {some F}")
    put("alias-id","one sig F0 extends F {} { this.l = x0 } fact {some F}")
    put("holes","fact {all z: childrenAndSelfOf[root.l.l]+childrenAndSelfOf[root.l.r.l] | z not in G}","G,->",2)
    put("body","fact {all z:childrenAndSelfOf[root.l] | z in Literal+F}")
    put("defs","fun conv[n:set DAGNode]:set DAGNode {n.^(l+r)} pred p[v:DAGNode]{x0 in conv[v]} fact {p[root] and root in G}")
    put("x-local","one sig xBound extends F {} fact {root=xBound}")
    put("hier","fact { root in F } soft[999999999999] fact {some G} soft[2] fact {no G} soft fact {one F}")
    for k,pr,pr2 in [("a",2,3),("b",3,2),("c",3,3),("d",0,0)]:
        put("rank-"+k,f"soft[{pr}] fact {{root in F and some F}} soft[{pr2}] fact {{root in G}}")
    put("signed","fact {maxsome[2] Literal softno[2] DAGNode minsome[2] l}")
    put("ap-only","fact {root=x0}","prop",0)
    put("nodflt","fact {root=x0}",q=0,target="x0")
    put("display","fact {some Literal}","F",1,target="F(x0)")
    put("display-miss","fact {root in G}","G",1,target="x0")
    put("fixed-improve","fact { maxsome[3] (And & childrenAndSelfOf[root] + root) }","&,F",2)
    put("improve","fact {some Literal} soft[2] fact {some (And & childrenAndSelfOf[root])} soft[1] fact {no Literal}","&,F",3)
    put("inherit","fact { root=x0 } soft[1] fact {no Literal}","&,F",3)
    put("stop","fact {root in F}","&,F",3)
    put("empty-prefix","fact {some (And & subNodes[root])}","&,F",3)
    put("optional-zero","fact {root=x0}","&,F",2,optional={"B0":"And"},objectives=[dict(kind="retain-pairs",items=[["B0","x0"]])])
    put("ports","one sig A extends And {} fact {root=A A.l=x0 A.r=x0}","&",1,objectives=[
         dict(kind="retain-ports",items=[["A","L","x0"],["A","R","x0"]]),
         dict(kind="retain-pairs",items=[["A","x0"],["A","x0"]]),dict(kind="min-size")])
    put("dense","fact {#DAGNode=5 #subNodes[root]=5 no l & r}","&",3,
        "1,1::0\n---\n0,0::0",n=2)
    put("word1","fact {#childrenAndSelfOf[root]=4}","X,F",3)
    put("word2","fact {#childrenAndSelfOf[root]=4}","X,F",3,"1;0::0\n---\n0;1::0")
    put("word3","fact {#childrenAndSelfOf[root]=4}","X,F",3,"1;1;1::1\n---\n0;0::1")
    put("word4","fact {#childrenAndSelfOf[root]=4}","X,F",3,"0;1::0\n---\n1;0::0")
    put("word5","fact {#childrenAndSelfOf[root]=4}","X,F",3,"0;1::1\n---\n1;0::1")
    put("shape9","fact {root in X}","X,F",2,"1;1;1;1;1;1;1;1;0::0\n---\n0::0")
    for name,sample in [("now","0,1::0\n---\n1,0::0"),("prefix","1,0;0,1::1\n---\n0,0;0,1::1"),
                        ("never","1,0;1,0::0\n---\n0,0::0")]:
        put("until-"+name,"fact {root in Until root.l=x0 root.r=x1}","U",1,sample,n=2)
    put("nested","fact {root in Until root.l=root.r root.l in Until root.l.l=x0 root.l.r=x1}",
        "U",2,"1,0;0,1::1\n---\n1,0::0",n=2)
    put("u-block","fact {root in Until root.r=x0 one Until #subNodes[root]=4}","U,F",3)
    put("unicode","/* 界🧮 */ fact {\r\nroot in F // --- ignored\r\n one F }")
    put("short","fact {some F}","F",1,"1,0;1::2\n---\n0,0,1;0::",n=2)
    put("negative","fact {root in G}","G",1,"\n---\n0::")
    put("positive","fact {root in G}","G",1,"1::\n---\n")
    rng=random.Random(550192)
    sign=["0;1::0","1::0","1;0::1","0::0"]
    for i in range(32):
        sort=rng.choice(["F","G","Until"])
        case=rng.choice(["some {}","no {}","one {}","lone {}","root in {}"]).format(sort)
        tail=rng.choice(["maxsome[2] subNodes[root]","softno (l+r)","minsome[2] Literal",
                         "all w:F | some w.l","all f:G | some f.l & Literal or some f.l & F"])
        put("seed550192-%02d"%i,"fact { "+case+" "+tail+" }","U,G,F",2,"\n---\n".join(rng.sample(sign,2)))
    for i,s in enumerate(["root in Foo","root in F a.l = x0","all and:F | some F","all or:F | some F",
                          "all some:G | some G","some ~F","some ^G","some (l + G)","some (G & l)",
                          "some (l <: G)","some G.F","some {x:G | x.l}","some disj a,a:G | some a",
                          "x0.unknown=x0","root in F and","one G iff G.l","minsome true","no & F",
                          "all 2v:F | some F","no #F","forall f:G | some f","root in G + 2","root in F } fact { i in F",
                          "some G => F else false","some (root -> false)","some a:G | #a",
                          "all f:F | f in F f.l in Literal","maxsome[-1] G","root in G ☃"]):
        put("bad-%02d"%i,"fact {"+s+"}",status="INVALID_INPUT")
    for k in ["negative-loop","beyond","empty-column","utf","json-repeat","json-tail","json-neg"]:
        f=put(k,"fact { root in F }",status="INVALID_INPUT")
        if k.startswith("json"):
            f=f.with_suffix(".json")
            data=f.read_bytes()
            f.write_bytes(data+b"{}" if k=="json-tail" else data.replace(b'"B": 3',b'"B": -1' if k=="json-neg" else b'"B": 3,"B":3'))
        else:
            f.write_bytes(f.read_bytes().replace(b"1::0",{"negative-loop":b"1::-1","beyond":b"1::2","empty-column":b"1,::0","utf":b"\xff::0"}[k]))
    for i,s in enumerate(["pred f[x:G] { f[x] } fact {some G}","fact {some Trace}","fact {all f:set F | no f}"]):
        put(f"outside-{i}",s,status="UNSUPPORTED")
    return cases


def cross(request,out):
    """Check even infeasible legal graphs, before taking any optimum."""
    raw,data,p=frontend.load(request)
    spec=parse(request)
    same(p,spec,request.name)
    a=domain.allocate(p,p["B"])
    count=0
    split={}
    import hashlib
    all_digest=hashlib.sha256()
    for g in enumerate_graphs(spec,p["B"]):
        src=verify_graph(spec,p["B"],g)
        direct=domain.verify(p,a,g,"atlas-release",True,diagnostic=True)
        gold=dict(src,gains=gains(src["objective"],src["directions"]))
        # Include the full truth partition, rows and individual signed contributions.
        try:
            same(direct,gold,"fixed graph")
        except ValueError:
            (out/"first-difference.json").write_text(json.dumps(dict(task=request.name,graph=g,source=gold,actual=direct)))
            raise
        key=str(int(src["structural"]))+str(int(all(src["samples"])))
        split[key]=split.get(key,0)+1
        all_digest.update(json.dumps([g,gold],sort_keys=True).encode())
        count+=1
    return dict(graphs=count,histogram=split,graphAndValueHash=all_digest.hexdigest())


def paired(dst):
    # Only a constraint changes. The graphs still carry identical AP tests.
    graphs=[[["x0",[]],["F",[0]],["F",[1]]],[["x0",[]],["F",[0]],["G",[1]]]]
    positive=["root in F","not (root in G)","root in F && some root.l","root in F or no F",
              "(root in F iff some F)","some F => no G","some F => root in F else no F",
              "no G","some disj x,y:F | x->y in l","lone x:DAGNode | some G",
              "some x:F | some y:x.~l | y in F","all x:F | (some x:F | x=root)",
              "one x:F | x=root","all x:F,y:x.l | root in F","G = none","root in F+G-G",
              "some F & root","some (F <: l :> F)","some {x:F | x in root}","some {x,y:F | x->y in l}",
              "some root.^(l+r) & F and root in F","root in root.*(l+r) & F","root in x0.~l.~l & F",
              "some (F->F) & l","#F >= 2","#F > 1","#F != 1","#F = 2","#G <= 0","#G < 1",
              "minsome (root & F)","maxsome (root & F)"]
    out={}
    for i,expr in enumerate(positive+["ok[root] and root in below[root]"]):
        pre="fun below[z:DAGNode]:set DAGNode {z.*l} pred ok[q:DAGNode] {q in F} " if i==len(positive) else ""
        name="paired-%02d"%i
        data=("1::0\n---\n0::0\n---\nF,G\n---\n[2]\n---\n\n---\n"+pre+"fact {"+expr+"}").encode()
        raw=json.dumps(dict(schema=1,trace=name+".trace",B=3)).encode()
        (dst/(name+".trace")).write_bytes(data)
        f=dst/(name+".json")
        f.write_bytes(raw)
        p=parse(f)
        same(p,frontend.compile_bytes(raw,data),"fixed pair")
        results=[]
        for nodes,expected in zip(graphs,[True,False]):
            g=dict(nodes=nodes,root=2,names={})
            value=verify_graph(p,3,g)
            same(value["structural"],expected,expr)
            actual=domain.verify(p,domain.allocate(p,3),g,"atlas-release",True,True)
            same(actual,dict(value,gains=gains(value["objective"],value["directions"])),expr)
            results.append(value)
        out[name]=dict(expression=expr,values=results)
    return dict(graphs=graphs,cases=out)
