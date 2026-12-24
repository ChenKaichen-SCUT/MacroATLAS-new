"""Committed independent generator. Held-out words depend on the frozen candidate object."""
from pathlib import Path
import json,hashlib,random
from independent import external,universe

def create(where,revision=None):
    where=Path(where)
    where.mkdir(parents=True)
    jobs={}
    def put(name,decl,hard,old=None,*,op="F,G",q=2,w="1,1::0\n---\n0,0::0",extra=None,project=True):
        if old:hard+=" maxsome[2] subDAG[root] & ("+old+")"
        src=where/(name+".trace")
        src.write_text(w+f"\n---\n{op}\n---\n[{q}]\n---\n---\n"+decl+" fact { "+hard+" }\n")
        if extra:
            f=where/(name+".json")
            f.write_text(json.dumps(dict(schema=1,trace=src.name,B=q+len(w.split("::")[0].split(';')[0].split(',')),**extra)))
            src=f
        jobs[name]=(src,project)
    h="one sig H extends F {}"
    pair="one sig Ux extends And {}"
    duo="Ux->x0+Ux->x1"
    old="H->x0"
    masks=["1,0::0\n---\n0,1::0","0,1::0\n---\n1,0::0"]
    if revision:
        assert len(revision)==40
        rng=random.Random(int(hashlib.sha256(("challenge/1/"+revision).encode()).hexdigest(),16))
        for i in range(12):
            j=i%2
            label,symbol=rng.choice([("And","&"),("Or","|"),("Until","U"),("Imply","->")])
            name="B"+str(rng.randrange(10**6))
            spec=f"one sig {name} extends {label} {{}}"
            facts=[f"root={name}",f"{name} in root.*(l+r)"]
            if i%3==1:facts.append(f"{name}.l={name}.r")
            if i%3==2:facts.append(f"{name}.l!=x{j}")
            vals=[name+"->x0",name+"->x1","root->x"+str(j)]
            rng.shuffle(vals);rng.shuffle(facts)
            put("unseen"+str(i),spec," ".join(facts)," + ".join(vals),op=symbol,q=1+(i//6),w=masks[j])
        return jobs
    put("unary",h,"root=H",old+"+H->x1+H->x2",op="F",q=1,w="1,1,1::0\n---\n0,0,0::0")
    put("repeat",pair,"root=Ux Ux.l=Ux.r",duo,op="&",q=1)
    put("different",pair,"root=Ux Ux.l!=Ux.r",duo,op="&",q=1)
    put("occupied",pair,"root=Ux Ux.l=x2",duo,op="&",q=1,w="1,1,1::0\n---\n0,0,0::0")
    put("role",pair,"root=Ux Ux.l=Ux.r",op="&",q=1,extra=dict(objectives=[dict(kind='retain-ports',items=[["Ux",r,"x0"] for r in "LR"])]))
    put("alias",h+" one sig V extends H {}","root=V",old+"+V->x0+root->x0",q=1)
    put("duplicate",h,"root=H maxsome[2] subDAG[root] & (H->x0)",old,q=1)
    put("disconnected",h+" one sig J extends G {}","root=H J.l=H",old+"+J->H")
    put("forced",h+" one sig J extends G {}","root=H J.l=x0",old)
    put("guard",h,"root=H root in G => maxsome[2] subDAG[root] & (H->x0)")
    put("empty",h,"root=H no G all g:G | maxsome[2] subDAG[root] & (H->x1)")
    put("mixed",h,"root=H minsome[2] F",old)
    put("otherRank",h,"root=H maxsome[3] F",old)
    put("optional",h,"root=H",extra=dict(optional=dict(J="G"),objectives=[dict(kind="retain-pairs",items=[["J","x1"]])]))
    put("json",h,"root=H",extra=dict(objectives=[dict(kind="retain-pairs",items=[["H","x0"],["H","x0"]])]))
    put("extend",h,"root=H (some G or some G)",old)
    put("saturated",pair,"root=Ux",duo,op="&",w=masks[0])
    put("observed",pair,"root=Ux #DAGNode>=0",duo,op="&",w=masks[0])
    put("incomplete",pair,"root=Ux","Ux->x1",op="&",w=masks[0])
    put("reverse",pair,"root=Ux Ux.r=x1",duo,op="&",q=1,w=masks[0])
    put("newChild",pair,"root=Ux","Ux->x0",op="&",q=1,w="1,1::0\n---\n1,0::0")
    put("withdraw",pair,"root=Ux (Ux.l!=Ux.r or Ux.l!=Ux.r)","Ux->x0",op="&",q=1)
    put("nested","one sig Sx,T extends Until {}","root=Sx Sx.l=T T.l=x0","Sx->T+T->x0+Sx->x1+T->x1",op="U")
    put("anonymous","","root in G or root in F")
    put("missing",h,"root=H H.l!=x0",old,q=1)
    put("sameChild",h+" "+pair,"root=Ux Ux.l=H Ux.r=H","Ux->H+H->x1",op="F,&")
    put("shadow",h,"root=H all H:G | maxsome[2] subDAG[root] & (H->x0)")
    put("termzero",h,"root=H maxsome[0] subDAG[root] & (H->x0)")
    put("late",h,"root=H (some G or some G) maxsome[2] F",q=3,project=False)
    put("inheritedTie",pair,"root=Ux (Ux.l!=Ux.r or some F) minsome[2] Ux.l",op="&,F",q=2)
    put("cost",pair+" one sig J extends G {}","root=Ux",duo,op="&,G")
    put("needG",h,"root=H (#G=1 or #G=1)",old)
    put("tie",pair,"root=Ux Ux.l!=Ux.r minsome[2] (Ux.l + Ux.r)",op="&",q=2)
    put("delta",h,"root=H",op="F",q=2,extra=dict(objectives=[dict(kind="max-count",op="F")]))
    put("visible",h,"root=H",old,w=masks[0])
    put("flipped",h,"root=H",old,w=masks[1])
    put("commute",h,"root=H maxsome[2] (root->x0 + H->x0) & subDAG[root]",w=masks[0])
    helper=" fun old[H:DAGNode]: DAGNode -> DAGNode {H->x0} "
    put("helper",h+helper,"root=H maxsome[2] old[root] & subDAG[H]",w=masks[0])
    put("renamed","one sig V extends F {}","V=root","V->x1",w=masks[1])
    put("unfold",h,"root=H",old,w="1,0;1,0;1,0::1\n---\n0,1;0,1::0")
    put("orderA",pair,"root=Ux Ux.l=x0",duo,op="&",q=1,w="1,0::0\n1,1::0\n---\n0,0::0")
    put("orderB",pair,"Ux.l=x0 root=Ux","Ux->x1+Ux->x0",op="&",q=1,w="1,1::0\n1,0::0\n---\n0,0::0")
    return jobs

def large(where):
    # Sixteen distinct parent/child pairs, but # of their relation wraps to zero.
    decl=" ".join("one sig Z%d extends F {}"%i for i in range(16))
    edges=["Z%d->"%i+("Z%d"%(i+1) if i<15 else "x0") for i in range(16)]
    f=Path(where)/"wrap.trace"
    f.write_text("1::0\n---\n0::0\n---\nF\n---\n[16]\n---\n---\n"+decl+" fact { root=Z0 #(l+r)=0 maxsome[2] subDAG[root] & ("+" + ".join(edges)+") }\n")
    return f
