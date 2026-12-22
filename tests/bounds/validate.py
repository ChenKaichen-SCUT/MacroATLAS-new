"""G5. Only synthetic sources. Every exhaustive ASK gets a fresh DIMACS replay."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import json
from itertools import product
from collections import Counter
from audit5 import certificate, active, inference, source, model
from release import domain, frontend, gates, active_bounds, encoding, search
from release.inference import refine
from criteria import CASES, raw, witness, check
import attacks


def exact(p,bd,f):
    pool,h=source.truth(p,p["B"])
    for row in pool:
        g=row[-1]
        m=len(g["nodes"])-p["n"]
        d=sum(len(set(x))==2 for _,x in g["nodes"])
        seen={g["root"]}
        for _ in range(m):
            seen|={y for x in seen for y in g["nodes"][x][1]}
        l=sum(i<p["n"] for i in seen)
        counts=Counter(x for x,_ in g["nodes"][p["n"]:])
        u=sum(counts[x] for x in source.UNARY)
        assert not bd["conflict"]
        for k,val in dict(L=l,U=u,B=m-u,D=d,M=m,E=m+d).items(): assert bd[k]<=val,(k,bd[k],val)
        for k,v in bd["labels"].items(): assert v<=(p["n"] if k=="Literal" else counts[k])
        for h0 in range(m+1):
            z=active.region(f,h0,"test")
            assert z["edge"]<=m+d
            assert all(b is None or x<=b for x,b in zip(row[1],z["upper"],strict=True))
    return len(pool),sum(h.values())


def structural():
    check()
    total=sat=0
    expect={
        "path":(3,1,4),"swap":(3,0,3),"share":(3,0,3),"missing":(1,0,1),
        "strict":(1,0,1),"filter":(1,0,1),"two":(1,1,2),"three":(2,2,4),
        "hidden":(1,0,1),"double":(2,2,4),"alias":(1,0,1),"guard":(2,0,2),
        "empty":(1,0,1),"cycle":(1,0,1),"shadow":(1,0,1),"either":(1,0,1),
        "choose":(2,0,2),"one":(2,0,2),"signed":(2,0,2),"outside":(1,0,1),
        "raised":(1,0,1),"helper":(3,1,4),"soft":(3,0,3),"local":(1,1,2),
        "owner":(2,0,2),"helperbind":(2,0,2),"propagate":(2,0,2),"repeated":(2,0,2)}
    for k,case in CASES.items():
        p=source.read_bytes(*raw(case))
        a=model.allocation(p,p["B"],None)
        b=domain.bound(p,a)
        inference.replay(p,a,json.loads(json.dumps(b)),model.same)
        f=active_bounds.derive(p,a,b)
        model.same(f,active.derive(p,a,b),"ceiling")
        assert b["conflict"]==(witness(case) is None)
        if k in expect: assert (b["M"],b["D"],b["E"])==expect[k],k
        if k=="either": assert "excludes root Literal" in b["common"] and b["U"]==1 and b["labels"]["F"]==b["labels"]["G"]==0
        if k=="arm": assert b["U"]==b["B"]==0
        if k in ("empty","cycle","shadow"): assert b["labels"]["Neg" if k=="empty" else "F"]==0
        if k=="missing": assert not b["labels"]["F"]
        hits,graphs=exact(p,b,f)
        print("exact",k,graphs,hits,len(b["facts"]),b.get("M"),b.get("D"),b.get("E"))
        total+=graphs
        sat+=hits
    print("structures, feasible",total,sat)
    q=1
    for lo in (0,1,8,15,16,17,32):
        for hi in range(lo,55):
            for r in range(16):
                xs=[x for x in range(lo,hi+1) if x%16==r]
                assert refine(lo,hi,{r})==([min(xs),max(xs)] if xs else [1,0])
                q+=1
    assert refine(1,10**300,{0})==[16,10**300]
    for expr,interval in [("=0",[0,16]),("<0",[8,15]),("=1",[1,17])]:
        p=source.read_bytes(*raw((1,17,"G","#G"+expr)))
        b=domain.bound(p,domain.allocate(p))
        assert b["facts"][-1]["conclusion"]["ranges"]["G"]==interval
    print("residue intervals",q)
    for i in (1,2,3,5,11):
        p=source.read_bytes(*raw((1,i,"G"," ".join("root"+".l"*j+" in G" for j in range(i)))))
        b=domain.bound(p,domain.allocate(p))
        assert b["M"]==i and not b["conflict"]
    # High unknown, inactive cost and simultaneous rewards.
    for code,hi in [("soft fact { some G and some F and some Imply }",[-1]),
                  ("fact { no G implies minsome[1] Imply }",[0,-4]),
                  ("fact { maxsome[2] (G+F) }",[None,-4])]:
        case=CASES["path"]
        p=source.read_bytes(*raw((*case[:3],"fact { "+case[3]+" } "+code)))
        a=domain.allocate(p)
        f=active_bounds.derive(p,a,domain.bound(p,a))
        assert active_bounds.optimistic(f,4)==hi
    assert not active_bounds.excludes([None,-5],[2,-2])
    # Directed product of small programs. No filename or oracle inside analysis.
    count=points=0
    for root,extra in product(["root=x0","root in F","root in And","some F","one And"],
         ["root.l.r in F","some root.l","no root.r","no (l & r)","root.l=root.r",
          "all x:F | x.l in Literal","some disj x,y:DAGNode | x!=y","one F or one And",
          "some And implies root in F", "all y: root.*(l+r) | no (y.l & y.r)",
          "#F = 0", "some F implies some And else root=x0"]):
        case=(2,2,"&,F","("+root+") ("+extra+")")
        p=source.read_bytes(*raw(case))
        a=domain.allocate(p)
        bd=domain.bound(p,a)
        inference.replay(p,a,json.loads(json.dumps(bd)),model.same)
        points+=exact(p,bd,active_bounds.derive(p,a,bd))[1]
        count+=1
    print("crossed inputs and graphs",count,points)


def gates_check():
    c=gates.Circuit()
    x,y=c.variable("x"),c.variable("y")
    for xs in [[],[x,x,-x,1,-1,y],[x,-y],[-x,x],[1],[-1]]:
        outputs=[c.all(xs),c.any(xs),c.same(x,-y)]+[c.at_least(xs,k) for k in range(-1,len(xs)+2)]
        for a,b in product((False,True),repeat=2):
            bit=c.evaluate([k for k,on in [(x,a),(y,b)] if on])
            seq=list(map(bit,xs))
            assert list(map(bit,outputs))==[all(seq),any(seq),a!=b]+[sum(seq)>=k for k in range(-1,len(xs)+2)]
            assert all(any(map(bit,z)) for z in model.clauses(c))
    assert c.cnf(1)==model.encoded(c)
    print("gate truth",len(c.defs)-1)


LOCK=("1---0---G,F,X---[1]------fact { root in G+F+X } "
      "soft[4] fact { root in G and root in F and root in X } "
      +"soft[2] fact { root in G } "*4+"soft[1] fact { root in X }")
CUSTOM={
    "locks":LOCK,
    "late":"1---0---G,F---[2]------fact { root in G } soft[3] fact { some F }",
    "emptynew":"1---0---G,F---[2]------fact { root in G } fact { not (no F) }",
    "unknown":"1---0---G,F---[2]------fact { root=x0 one (G+F) maxsome[2] (F+G) }",
    "basefalse":"1---1---G---[1]------fact { root in G }",
    "cost":"1---0---G---[8]------fact { "+" ".join("root"+".l"*j+" in G" for j in range(8))+" }",
    "nested":"1,0;1,0;0,1::1---1,0::0---U---[2]------fact { root in Until root.l=x0 root.r in Until root.r.l=x0 root.r.r=x1 }",
    "immediate":"0,1::0---1,0::0---U---[1]------fact { root in Until root.l=x0 root.r=x1 }",
    "falseuntil":"1,0::0------U---[1]------fact { root in Until root.l=x0 root.r=x1 }"
}


def integration(out):
    out.mkdir()
    runs={}
    for name in [*CASES,*CUSTOM]:
        d=out/name
        d.mkdir()
        if name in CASES:
            task=d/"test.json"
            data,z=raw(CASES[name])
            task.write_bytes(data)
        else:
            task=d/"test.trace"
            z=CUSTOM[name].encode()
        (d/"test.trace").write_bytes(z)
        run=d/"run"
        r=search.solve(task,run,30000)
        print("integration",name,r["status"],r["actualCalls"],r["objective"],r["diagnostic"],flush=True)
        certificate.verify(task,run,timeout_ms=30000,exhaustive=True)
        runs[name]=(task,run,r)
    for name in ("path","helper","two","three"):
        r=runs[name][2]
        assert r["actualCalls"]==1 and r["steps"][0]["locks"][0]["reason"]=="BOUND_MET"
    assert runs["basefalse"][2]["loadConflicts"]==1 and not runs["basefalse"][2]["actualCalls"]
    assert runs["cost"][2]["gains"]==[-8]
    assert runs["falseuntil"][2]["status"]=="UNSAT"
    assert runs["nested"][2]["status"]==runs["immediate"][2]["status"]=="OPTIMAL"
    r=runs["late"][2]
    assert r["gains"]==[1,-2] and r["steps"][0]["gains"]==[0,-1] and not r["steps"][1]["inherited"]
    first=runs["emptynew"][2]["steps"][0]
    assert first["M_lb"]==first["E_lb"]==first["m"]==2 and first["byKind"]["LEVEL"][0]==0
    assert first["gains"]==runs["emptynew"][2]["gains"]==[-2]
    # Genuine empty-prefix coverage now lives in closure's D01 and D02.
    # For the weaker d02bd78 order see artifacts/bounds/synthetic.zip.
    assert runs["unknown"][2]["steps"][1]["inherited"]
    r=runs["locks"][2]
    assert r["baseBuilds"]==r["solverInstances"]==r["baseLoads"]==1 and r["appendBatches"]>=1
    logs=certificate.lines(runs["locks"][1]/"step-1-1/queries.jsonl")
    assert r["actualCalls"]>=3 and any(not a["candidate"] and b["candidate"] and b["cursor"]>a["cursor"]
               and b["query"]["locks"]!=a["query"]["locks"] for a,b in zip(logs,logs[1:]))
    assert not any(runs[k][2]["alloyRenderCalls"] or runs[k][2]["kodkodTranslateCalls"]
                   or runs[k][2]["alloyParseCalls"] for k in runs)
    def attack(name,changes):
        attacks.mutate(name,*runs[name][:2],30000,changes)
    attack("path",attacks.PATH)
    attack("alias",[( "alias","bounds.json",lambda x:x["allocation"]["aliases"].update(bb="bb"))])
    attack("soft",[("omit reward","target.json",lambda x:x["upper"].__setitem__(0,0))])
    attack("unknown",[("unknown","target.json",lambda x:x["upper"].__setitem__(0,0)),
                      ("inherit","step-2-*/result.json",lambda x:x.update(fromCall=0))])
    attack("late",[("better","step-2-*/queries.jsonl",lambda x:x[0]["query"].update(incumbent=[0,-2]))])
    attack("locks",[
        ("EQ",attacks.QUERY,lambda x:x[-1]["query"]["locks"].append(0)),
        ("persistent",attacks.QUERY,lambda x:x[2]["assumptions"].extend(x[1]["assumptions"])),
        ("missing append",attacks.EVENTS,lambda x:x.__delitem__(slice(4,6))),
        ("duplicate append",attacks.EVENTS,lambda x:x.__setitem__(slice(4,4),x[4:6])),
        ("id",attacks.EVENTS,lambda x:x[4]["header"].__setitem__(9,1)),
        ("sequence",attacks.EVENTS,lambda x:x[2]["header"].__setitem__(5,9))])


if __name__=="__main__":
    structural()
    gates_check()
    integration(Path(sys.argv[1]))
