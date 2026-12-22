"""Source-first witnesses and countermodels. Executable without a solver."""
from pathlib import Path
from itertools import product
from types import SimpleNamespace
import json
from audit5 import source, inference, model

SEP="all v: root.*(l+r) | no (v.l.*(l+r) & v.r.*(l+r) & Literal)"
PL="root in G root.l in Imply root.l.r in F "
# n, q, ops, required program, one attainer in children-first order.
# Last vertex is root except where explicitly specified.
P=[("F",1),("Imply",0,2),("G",3)]
SH=[("F",0),("Imply",2,2),("G",3)]
CASES={
 "path":(2,3,"G,->,F",PL+SEP,P),
 "swap":(1,3,"X,&,G","root in X root.l in And root.l.l in G",[("G",0),("And",1,0),("X",2)]),
 "missing":(1,1,"G,F","root in G root.l.r in F",[("G",0)]),
 "share":(2,3,"G,->,F",PL,SH),
 "strict":(1,1,"&","root in And "+SEP.replace(".*(l+r) &",".^(l+r) &"),[("And",0,0)]),
 "filter":(2,1,"&","root in And "+SEP.replace("Literal","x0"),[("And",1,1)]),
 "two":(2,1,"&","x0 in childrenAndSelfOf[root] x1 in root.*(l+r)",[("And",0,1)]),
 "three":(3,2,"&","x0 in subNodes[root] x1 in subNodes[root] x2 in subNodes[root]",[("And",0,1),("And",2,3)]),
 "hidden":(2,1,"G","root in G // x1 in subNodes[root]\n",[("G",0)]),
 "double":(2,2,"&","one sig aa,bb extends And {} fact { no (r & l) }",[("And",0,1),("And",1,0)],{"aa":2,"bb":3}),
 "alias":(1,1,"U","one sig aa extends Until {} one sig bb extends aa {} fact { root=aa root in Until }",[("Until",0,0)],{"aa":1,"bb":1}),
 "guard":(1,2,"G,F","root in G (some G implies root.l in F)",[("F",0),("G",1)]),
 "empty":(1,1,"!,G","root in G all n: Neg | n.l in Literal",[("G",0)]),
 "cycle":(1,1,"G,F","root in G (some F implies some F)",[("G",0)]),
 "shadow":(1,1,"G,F","root in G all root: F | root in F",[("G",0)]),
 "either":(1,1,"G,F","root in G or root in F",[("G",0)]),
 "arm":(1,1,"&,F","root in F or root in And",[("And",0,0)]),
 "choose":(1,2,"G","some disj a,b: G | a != b",[("G",0),("G",0)]),
 "one":(1,2,"G,F","one G some F",[("G",0),("F",0)]),
 "signed":(1,2,"G","#G >= 2",[("G",0),("G",0)]),
 "outside":(1,1,"F","one sig aa extends F {} fact { root=x0 }",[("F",0)],{"aa":1},0),
 "raised":(1,0,"G","one sig aa extends G {}",[("G",0)],{"aa":1}),
 "helper":(2,3,"G,->,F","fun down[z: DAGNode]: set DAGNode { z.*(r+l) } fact { root in G and root.l in Imply } fact { root.l.r in F all h: down[root] | (Literal & down[h.r] & down[h.l]) = none }",P),
 "soft":(2,3,"G,->,F","fact { "+PL+" } soft fact { "+SEP+" }",SH),
 "disjunct":(1,1,"G,F","(some F implies root in F else root in G)",[("G",0)]),
 "local":(2,1,"&","root in And all y: And & subNodes[root] | no (y.r & y.l)",[("And",0,1)]),
 "same":(1,1,"G","root=G root.l=x0",[("G",0)]),
 "self":(1,1,"G","root in G (all x: G | x in G)",[("G",0)]),
 "propagate":(1,2,"G,F","root in (G+F) root.l in (G+F)",[("G",0),("F",1)]),
 "repeated":(1,2,"G","root in G root.l in G",[("G",0),("G",1)]),
 "owner":(1,2,"G,F","one sig gg extends G {} { l in F } fact { root=gg }",[("F",0),("G",1)],{"gg":2}),
 "inclusion":(1,1,"G,F","root.l.r in G one F",[("F",0)]),
 "strictalias":(1,1,"G","root in G all v: root.^(l+r) | v in Literal",[("G",0)]),
 "helperbind":(1,2,"G,F","pred chain[a:DAGNode] { a in G a.l in F } fact { chain[root] }",[("F",0),("G",1)]),
 "selfguard":(1,1,"G,F","root in G (some F implies some F) (all x:F | some F)",[("G",0)]),
 "emptyarm":(1,1,"G,F","root in G (no G implies some F else root in G)",[("G",0)]),
 "shadow2":(1,1,"G,F","root in G all x:G | (all x:F | x in F)",[("G",0)]),
 "over":(1,1,"G","root in G root.l in G",None),
 "loop":(1,2,"G","root in G root.l=root",None),
 "no":(1,1,"G","root in G no G",None),
 "labels":(1,2,"G,F","root in G root in F",None),
 "bind":(1,1,"G","some disj a,b: G | a=b",None),
 "zero":(1,0,"G","root=x0",None),
}


def raw(case):
    n,q,ops,facts=case[:4]
    if not facts.startswith(("fact ","one sig ","fun ","pred ","soft ")): facts="fact { "+facts+" }"
    envelope=json.dumps(dict(schema=1,trace="test.trace",B=n+q)).encode()
    trace=(",".join("1"*n)+"\n---\n---\n"+ops+f"\n---\n[{q}]\n---\nG(x1)\n---\n"+facts+"\n").encode()
    return envelope,trace


def witness(case):
    n,q,ops,facts,operators,*extra=case
    if operators is None: return None
    nodes=[[f"x{i}",[]] for i in range(n)]+[[x,list(y)] for x,*y in operators]
    return dict(nodes=nodes,root=extra[1] if len(extra)>1 else len(nodes)-1,names=extra[0] if extra else {})


def rejects(fn):
    try: fn()
    except (source.Invalid,AssertionError,ValueError,IndexError,KeyError,TypeError): return
    raise AssertionError("mutation accepted")


def check():
    for k,v in CASES.items():
        print(k,flush=True)
        g=witness(v)
        p=source.read_bytes(*raw(v))
        a=model.allocation(p,p["B"],None)
        ctx=inference.Context(p,a,inference.roots(p))
        if g:
            z=source.verify_graph(p,p["B"],g)
            assert z["structural"] and all(z["samples"]),(k,z)
        else: assert not source.truth(p,p["B"])[0]
        if k=="empty": rejects(lambda:ctx.prove(("T","root",("Neg",))))
        if k=="missing": rejects(lambda:ctx.prove(("live","root.l.r")))
        if k in {"strict","filter"}: assert not ctx.separated("v")
        if k=="share": rejects(lambda:ctx.prove(("D","root.l")))
        if k=="alias": rejects(lambda:ctx.prove(("neq","aa","bb")))
    c=SimpleNamespace(defs=[None,("true",()),("var",()),("var",()),("and",(-2,3)),("iff",(2,-4))],
                      inputs={"p":2,"q":3},facts=[])
    gold=[(1,),(-4,-2),(-4,3),(4,2,-3),(-5,-2,-4),(-5,2,4),(5,2,-4),(5,-2,4)]
    assert list(model.clauses(c))==gold
    for i in range(len(gold)):
        bad=gold.copy()
        bad[i]=(-bad[i][0],*bad[i][1:])
        rejects(lambda:model.same(bad,list(model.clauses(c)),"polarity"))
    for p,q in product((0,1),repeat=2):
        vals=[]
        for a,b in product((0,1),repeat=2):
            args=[None,1,p,q,a,b]
            if all(any(args[abs(l)]==(l>0) for l in row) for row in gold): vals.append((a,b))
        assert vals==[(not p and q,p==(not (not p and q)))]
    print("source cases",len(CASES),"polarity mutations",len(gold))


if __name__=="__main__": check()
