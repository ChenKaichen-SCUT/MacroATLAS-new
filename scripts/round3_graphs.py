"""Direct original-fact checks on prescribed graphs. No expected truth enters either front end."""
import argparse
from collections import Counter
from copy import copy
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
ALPHABET="!,X,F,G,&,|,->,U"
LABELS=["Neg","X","F","G","And","Or","Imply","Until"]
SIZE={"kind":"min-size"}
POS="1,0,1;1,1,0;0,1,0::1"
NEG="1,0,0;1,0,0;1,0,0::1"


def save(p,v):
    p.write_text(json.dumps(v,indent=2,ensure_ascii=False)+"\n")


def witness_truth(g,line):
    """Direct lasso future lists, including the first witness for each strong U."""
    raw,loop=line.split("::")
    values=[[int(x) for x in state.split(",")] for state in raw.split(";")]
    n=len(values)
    successor=list(range(1,n))+[int(loop)]
    def future(i):
        row=[]
        while i not in row:
            row.append(i)
            i=successor[i]
        return row
    paths=[future(i) for i in range(n)]
    truth=[]
    for op,*args in g:
        def at(i):
            if op.startswith("x"):
                return bool(values[i][int(op[1:])])
            left=truth[args[0]]
            if op=="Neg":return not left[i]
            if op=="X":return left[successor[i]]
            if op=="F":return any(left[j] for j in paths[i])
            if op=="G":return all(left[j] for j in paths[i])
            right=truth[args[1]]
            if op=="Until":
                return any(right[j] and all(left[h] for h in paths[i][:k]) for k,j in enumerate(paths[i]))
            return {"And":left[i] and right[i],"Or":left[i] or right[i],"Imply":not left[i] or right[i]}[op]
        truth.append([at(i) for i in range(n)])
    return truth[-1][0]


def scores(g,names,goals):
    ids={**{row[0]:i for i,row in enumerate(g) if row[0].startswith("x")},**names}
    def hit(row):
        if row[0] not in ids or row[-1] not in ids:return False
        args=g[ids[row[0]]][1:]
        if len(row)==2:return ids[row[-1]] in args
        return args[int(row[1]=="R")]==ids[row[2]]
    return [len(g) if s["kind"]=="min-size" else sum(x[0]==s["op"] for x in g)
            if s.get("op") else sum(hit(x) for x in set(map(tuple,s["items"]))) for s in goals]


def native(g,names,raw):
    assert {i for row in g for i in row[1:]}==set(range(len(g)-1))
    assert all(0<=i<k for k,row in enumerate(g) for i in row[1:])
    ids={i:n for n,i in names.items()}
    labels=[ids.get(i,n[0] if n[0].startswith("x") else "Obj"+str(i)) for i,n in enumerate(g)]
    assert len(set(labels))==len(g)
    lines=["abstract sig DAGNode { l,r: lone DAGNode }",
           "sig Literal, "+", ".join(LABELS)+" extends DAGNode {}"]
    for i,(op,*_) in enumerate(g):
        if i not in ids:
            lines.append("one sig "+labels[i]+" extends "+("Literal" if op.startswith("x") else op)+" {}")
    for missing in sorted(set(re.findall(r"\bx[0-9]+\b",raw))-set(labels)):
        lines.append(f"one sig {missing} extends Literal {{}}")
    lines += ["fun root: one DAGNode { "+labels[-1]+" }",
              "fun childrenOf[d: set DAGNode]: set DAGNode { d.^(l+r) }",
              "fun childrenAndSelfOf[d: set DAGNode]: set DAGNode { d.*(l+r) }",
              "fun subDAG[d: set DAGNode]: DAGNode -> DAGNode { d.*(l+r) <: (l+r) }",
              "fact { DAGNode = "+" + ".join(labels)+" }"]
    for port,d in enumerate("lr",1):
        pairs=[labels[i]+"->"+labels[v[port]] for i,v in enumerate(g) if len(v)>port]
        lines.append("fact { "+(d+" = "+" + ".join(pairs) if pairs else "no "+d)+" }")
    return "\n".join(lines)+"\n"+raw+"\nrun {} for exactly "+str(len(g))+" DAGNode, 8 Int\n"


def fixtures():
    rows=[]
    def add(tag,facts,g,ok,bindings=None,goals=None,adapter=None):
        rows.append(dict(tag=tag,facts=facts,graph=g,ok=ok,bindings=bindings or {},goals=goals or [SIZE],adapter=adapter))
    def pair(tag,facts,yes,no,bindings=None,goals=None):
        for ok,g in [(True,yes),(False,no)]:
            add(tag+("-yes" if ok else "-no"),facts,g,ok,bindings,goals)
    a=[["x0"]]
    both=a+[["x1"]]
    u=both+[["Until",0,1]]
    f=a+[["F",0]]
    ff=f+[["F",1]]
    fm=both+[["F",1],["Until",0,2]]
    pair("label","fact { root in F }",f,a)
    pair("identity","one sig F0 extends F {} fact { root=F0 }",f,ff,{"F0":1})
    pair("reach","fact { x1 in root.*(l+r) x1 in childrenAndSelfOf[root] }",u,a)
    pair("below","one sig Until0 extends Until {} fact { root=Until0 x1 in childrenOf[Until0] }",
         fm,a+[["F",0],["F",1],["Until",0,2]],{"Until0":3})
    goals=[dict(kind="retain-ports",items=[["Until0","L","x0"],["Until0","R","F0"],["F0","C","x1"]]),
           dict(kind="retain-pairs",items=[["Until0","F0"],["Until0","F0"]]),
           dict(kind="min-count",op="Until"),SIZE]
    names={"Until0":3,"F0":2}
    pair("ports","one sig Until0 extends Until {} one sig F0 extends F {}\n"
         "fact { root=Until0 Until0.l=x0 Until0.r=F0 F0.l=x1 }",fm,
         both+[["F",1],["Until",2,0]],names,goals)
    pair("private","one sig Until0 extends Until {} fact { root=Until0 Until0.r=x1 }",
         both+[["F",0],["Until",2,1]],fm,{"Until0":3})
    pair("distinct","fact { no l & r }",u,a+[["Until",0,0]])
    tree="lone v.~(l+r)"
    single=f+[["Until",1,1]]
    split=f+[["F",0],["Until",1,2]]
    fork=f+[["X",1],["G",1],["Until",2,3]]
    pair("oneParent","fact { all v:DAGNode | "+tree+" }",single,split)
    pair("operatorParent","fact { all v:DAGNode - Literal | "+tree+" }",split,fork)
    pair("virtual","fact { all v:DAGNode - Literal | "+tree+" and root in G }",a,f)
    pair("nnf","fact { all v: Neg | v.l in Literal }",u, f+[["Neg",1]])
    prop="v in (Literal + Neg + And + Or + Imply)"
    pair("prop","fact { all v: DAGNode | "+prop+" }",both+[["Imply",0,1]],u)
    bools="all v: DAGNode | v in (Literal + Neg + And + Or)\nall w: Neg | w.l in Literal\n"
    cnf=both+[["Or",0,1],["And",2,1]]
    dnf=both+[["And",0,1],["Or",2,1]]
    pair("cnf","fact { "+bools+"all v: Or | no childrenOf[v] & And }",cnf,dnf)
    pair("dnf","fact { "+bools+"all v: And | no childrenOf[v] & Or }",dnf,cnf)
    global_arg="all v: childrenAndSelfOf[root.l] | "+prop
    outer="root in G root.l in Imply root.l.r in F"
    holes="all v: childrenAndSelfOf[root.l.l] + childrenAndSelfOf[root.l.r.l] | "+prop
    ordinary=both+[["F",1],["Imply",0,2],["G",3]]
    temporal=fm+[["Imply",3,2],["G",4]]
    pair("global","fact { root in G "+global_arg+" }",a+[["G",0]],f+[["G",1]])
    pair("outer","fact { "+outer+" }",temporal,both+[["Imply",0,1],["G",2]])
    pair("response","fact { "+outer+" "+holes+" }",ordinary,temporal)
    disjoint="(v.l.*(l+r) & v.r.*(l+r) & Literal) = none"
    pair("peterson","fact { x0 in root.*(l+r) x0 in root.*(l+r) all v: root.*(l+r) | "+disjoint+" }",fm,split)
    pair("voting","fact { root in G // all v: Neg | v.l in Literal\n }",
         a+[["Neg",0],["Neg",1],["G",2]],f)
    pair("votingNNF","fact { root in G all v: Neg | v.l in Literal }",a+[["G",0]],
         a+[["Neg",0],["Neg",1],["G",2]])
    pair("votingScoped","fact { all v: Neg | v.l in Literal and root in G }",f,a+[["Neg",0]])
    pair("orderedFacts","fact { #(F & childrenAndSelfOf[root]) >= 1 } fact { root in F }",f,a)
    pair("swappedFacts","fact { root in F } fact { #(F & childrenAndSelfOf[root]) >= 1 }",f,a)
    for cmp,n,yes,no in [("=",1,f,ff),("<",2,f,ff),(">",1,ff,f),(">=",2,ff,f),("<=",1,f,ff)]:
        pair("count"+str(len(rows)),"fact { #(F & childrenAndSelfOf[root]) "+cmp+str(n)+" }",yes,no)
    # Each binding family is exercised inside, outside, adjacent, renamed and grouped.
    for tag,domain,pred,base,good in [
        ("neg","Neg","v.l in Literal","",a),
        ("all","DAGNode",tree,"",a),
        ("ops","DAGNode - Literal",tree,"",a),
        ("prop","DAGNode",prop,"",a),
        ("cnf","Or","no childrenOf[v] & And",bools,a),
        ("dnf","And","no childrenOf[v] & Or",bools,a),
        ("pet","root.*(l+r)",disjoint,"",a),
        ("global","childrenAndSelfOf[root.l]",prop,"root in G ",a+[["G",0]]),
        ("holes","childrenAndSelfOf[root.l.l] + childrenAndSelfOf[root.l.r.l]",prop,outer+" ",ordinary)]:
        q="all v: "+domain+" | "
        closed="root in X"
        for j,body in enumerate([q+pred+" and "+closed,q+"("+closed+" && ("+pred+"))",
                    q+"("+pred+" and "+closed+" and "+closed+")",
                    "("+q+pred+") and "+closed,q+pred+" } fact { "+closed,q+pred+"\n"+closed,
                    re.sub(r"\bv\b","item",q+pred+" /* ) } */ &&\n"+closed)]):
            ok=domain in ("Neg","DAGNode - Literal","Or","And") and j in (0,1,2,6)
            add(f"forms-{tag}-{j}","fact { "+base+body+" }",good,ok)
    for suffix in ("antecedent","consequent"):
        directory="weaken_"+suffix
        raw=(ROOT/"datasets/original/weakening"/directory/(directory+"_10_10_10.trace")).read_text().split("---",5)[5]
        if suffix=="antecedent":
            v=both+[["Imply",0,1],["G",2]]
            w=both+[["Imply",1,0],["G",2]]
            mapping={"Imply0":2,"G0":3}
        else:
            v=both+[["x2"],["And",1,2],["Imply",0,3],["G",4]]
            w=both+[["x2"],["And",0,2],["Imply",1,3],["G",4]]
            mapping={"And0":3,"Imply0":4,"G0":5}
        pair("weak-"+suffix,raw,v,w,mapping)
        # Both second disjuncts, an additional unconditional conjunct, and the
        # dependent CNF/DNF body. The two extra operators share the same leaf.
        left=len(v)-2
        objects=v[:left]+[["And",0,1],["Or",1 if suffix=="antecedent" else 3,0],
                          ["Imply",left,left+1],["G",left+2]]
        bound={**mapping,"Imply0":left+2,"G0":left+3}
        bad=[row[:] for row in objects]
        bad[left]=["And",1,0]
        pair("weak-alt-"+suffix,raw,objects,bad,bound)
        bad=[row[:] for row in objects]
        bad[left+1]=["Or",0,1 if suffix=="antecedent" else 3]
        pair("weak-right-"+suffix,raw,objects,bad,bound)
        if suffix=="consequent":
            missing=[row[:] for row in objects]
            missing[3]=["And",2,2]
            pair("weak-and-id",raw,objects,missing,bound)
        renamed=re.sub(r"\bn\b","letter",re.sub(r"\bimply\b","arrow",raw))
        pair("renamed-"+suffix,renamed+"\nfact { root in G }",v,w,mapping)
    for family,filename in [("RR","order2"),("RA","final21")]:
        raw=(ROOT/("datasets/original/robot/"+family+"trace")/(filename+".trace")).read_text().split("---",5)[5]
        # Adapted optional identities. Remove only the declarations and old soft item.
        hard=re.sub(r"(?m)^ *(?:one sig|maxsome).*$","",raw)
        pairs=re.findall(r"(\w+)->(\w+)",raw)
        goals=[dict(kind="retain-pairs",items=pairs),SIZE]
        if family=="RR":
            g=both+[["F",0],["F",1],["And",2,3]]
            names={"F0":2,"F1":3,"And0":4}
        else:
            g=[["x0"],["x2"],["Neg",1],["G",2],["F",0],["And",3,4]]
            names={"Neg0":2,"G0":3,"F0":4,"And0":5}
        # Declare only the active names in this separately specified interpretation.
        decl="".join("one sig "+s+" extends "+g[i][0]+" {}\n" for s,i in names.items())
        add(family+"-active",raw,g,True,names,goals,decl+hard)
        add(family+"-absent",raw,both+[["And",0,1]],True,{},goals,hard)
        add(family+"-repeated",raw,a+[["And",0,0]],False,{},goals,hard)
        add(family+"-extra",raw+"\nfact { root in G }",g,False,names,goals,decl+hard+"\nfact { root in G }")
    return rows

def negative_profiles(out):
    """Require actual fragment rejection in both independently parsed requests."""
    from subprocess import run
    cases={}
    for f in fixtures():
        if f["tag"] in ("RA-active","RR-active"):
            cases[f["tag"]]=f["facts"].replace("root in And","all v: F | root in And")
        if f["tag"].startswith("weak-") and f["tag"] in ("weak-antecedent-yes","weak-consequent-yes"):
            cases[f["tag"]]=f["facts"].replace("Imply0.l.l = x0)","Imply0.l.l = x0) and root in G")
    assert len(cases)==4
    report={}
    for tag,facts in cases.items():
        folder=out/("negative-"+tag)
        folder.mkdir()
        trace=folder/"task.trace"
        trace.write_text(f"{POS}\n---\n{NEG}\n---\n{ALPHABET}\n---\n[4]\n---\n\n---\n{facts}")
        req=folder/"in.json"
        save(req,dict(schema=1,B=7,trace=trace.name))
        for engine in ("macro","smt"):
            cmd=[sys.executable,"-B","scripts/solve_extensions.py","--request",str(req),"--output",
                 str(folder/engine),"--engine",engine]
            with (folder/(engine+".log")).open("w") as log:
                print(json.dumps(cmd),file=log,flush=True)
                run(cmd,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,timeout=60,check=True)
            r=json.loads((folder/engine/"result.json").read_bytes())
            assert r["status"]=="UNSUPPORTED" and r["solverCalls"]==0 and not r["rounds"],(tag,r)
            report[tag+"-"+engine]=r["diagnostic"]
    save(out/"negative-profiles.json",report)


def execute(out,kit):
    out.mkdir()
    negative_profiles(out)
    rows=fixtures()
    jobs=[]
    for f in rows:
        tag,g,facts=f["tag"],f["graph"],f["facts"]
        base=out/tag
        B=max(3,len(g))
        trace=f"{POS}\n---\n{NEG}\n---\n{ALPHABET}\n---\n[{B-3}]\n---\n\n---\n{facts}"
        base.with_suffix(".trace").write_text(trace)
        request=dict(schema=1,B=B,trace=tag+".trace")
        if not f["adapter"]: request["objectives"]=f["goals"]
        save(base.with_suffix(".json"),request)
        base.with_suffix(".als").write_text(native(g,f["bindings"],f["adapter"] or facts))
        jobs.append(dict(name=tag,graph=g,bindings=f["bindings"],request=str(base.with_suffix(".json"))))
        f["sample"]=witness_truth(g,POS) and not witness_truth(g,NEG)
        f["vector"]=scores(g,f["bindings"],f["goals"])
    save(out/"inputs.json",jobs)
    (out/"models.txt").write_text("".join(j["name"]+".als\n" for j in jobs))
    jar=ROOT/"lib/AlloyMax-1.0.3.jar"
    cp=os.pathsep.join([str(ROOT/"target/test-classes"),str(ROOT/"target/classes"),str(jar),
                        (ROOT/"target/runtime-classpath.txt").read_text().strip()])
    cmds=[["java","-cp",str(jar),str(kit/"Native.java"),"models.txt"],
          ["java","-cp",cp,"cmu.s3d.ltl.macro.search.RoundTwoGraphs","inputs.json","kotlin.json"]]
    save(out/"commands.json",cmds)
    for tag,cmd in zip(["native","kotlin"],cmds):
        with (out/(tag+".log")).open("w") as log:
            subprocess.run(cmd,cwd=out,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=180)
    answers=dict(line.split() for line in (out/"native.log").read_text().splitlines())
    assert len(answers)==len(rows)
    sys.path.insert(0,str(ROOT/"baselines/oracle"))
    from extension_spec import Spec
    from extension_verify import verify
    coverage=[]
    for job,f,k in zip(jobs,rows,json.loads((out/"kotlin.json").read_bytes()),strict=True):
        name=f["tag"]
        spec=Spec(Path(job["request"]))
        assert name==k["name"]
        raw=answers[name+".als"]
        assert raw in ("SAT","UNSAT")
        w=dict(dag=[dict(op=op,args=cs) for op,*cs in f["graph"]],objective=f["vector"],bindings=f["bindings"])
        stripped=copy(spec)
        stripped.rules=[]
        structure=verify(spec,spec.hi,w,structural_only=True)
        sample=verify(stripped,spec.hi,w)
        passed=(k["structure"]==structure==f["ok"]==(raw=="SAT") and k["sample"]==sample==f["sample"]
                and k["vector"]==f["vector"] and verify(spec,spec.hi,w)==(structure and sample))
        coverage.append(dict(**f,native=raw,kotlin=k,python=dict(structure=structure,sample=sample,
            syntax=spec.syntax,rules=spec.rules),passed=passed))
    save(out/"comparison.json",coverage)
    rules=sorted({c["clause"]["rule"] for f in coverage for c in f["kotlin"]["clauses"]})
    errors=[r["tag"] for r in coverage if not r["passed"]]
    report=dict(checked=len(rows),rules=rules,differences=errors,adapted=sum(bool(r["adapter"]) for r in coverage))
    save(out/"summary.json",report)
    print(json.dumps(report))
    legacy = {"ROOT_LABEL","ROOT","DIRECT","BELOW","REACH","DISTINCT","NO_REUSE","NO_REUSE_OP",
              "NNF","COUNT","PROP","CNF","DNF","GLOBAL_PROP","RESPONSE","OUTER","DISJOINT_AP","WEAK_A","WEAK_C"}
    assert not errors and len(legacy)==19 and set(rules)==legacy|{"PATH_L","PATH_LR"},report


if __name__=="__main__":
    execute(*[Path(s).resolve() for s in sys.argv[1:]])
