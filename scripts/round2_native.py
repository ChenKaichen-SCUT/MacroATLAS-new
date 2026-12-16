"""Structural truth tables on fixed objects. Raw Alloy never passes through a project parser."""
import argparse
from copy import copy
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"baselines/oracle"))
from extension_spec import Spec
from extension_verify import verify


def save(path,obj):
    path.write_text(json.dumps(obj,indent=2)+"\n")


def fixed_model(graph, bindings, raw):
    names={i:s for s,i in bindings.items()}
    ids=[names.get(i,n[0] if n[0].startswith("x") else f"N{i}") for i,n in enumerate(graph)]
    lines=["abstract sig DAGNode { l,r: lone DAGNode }",
           "sig Literal, Neg, F, Until extends DAGNode {}"]
    for i,(op,*args) in enumerate(graph):
        if i not in names:
            label="Literal" if op.startswith("x") else op
            lines.append(f"one sig {ids[i]} extends {label} {{}}")
    lines.extend(["fun root: one DAGNode { "+ids[-1]+" }",
                  "fun childrenAndSelfOf[d: set DAGNode]: set DAGNode { d.*(l+r) }",
                  "fact { DAGNode = "+" + ".join(ids)+" }"])
    for j,role in enumerate("lr",1):
        rows=[f"({ids[i]} -> {ids[n[j]]})" for i,n in enumerate(graph) if len(n)>j]
        lines.append("fact { "+(role+" = "+" + ".join(rows) if rows else "no "+role)+" }")
    return "\n".join(lines)+"\n"+raw+"\nrun {} for 7 but 6 Int\n"


def extra(out):
    rows={}
    def add(tag,g,fact,ok,sample=True,names=None):
        aps=sum(n[0].startswith("x") for n in g)
        B=len(g)
        pos,neg=("0,1","1,0") if aps==2 else ("1","0")
        trace=f"{pos}::0\n---\n{neg}::0\n---\n!,F,U\n---\n[{B-aps}]\n---\n\n---\n{fact}\n"
        (out/(tag+".trace")).write_text(trace)
        save(out/(tag+".json"),dict(trace=tag+".trace",schema=1,B=B))
        name=tag+".als"
        raw=trace.split("---",5)[-1]
        (out/name).write_text(fixed_model(g,names or {},raw))
        rows[name]=dict(case=tag,graph=g,sampleOK=sample,bindings=names or {},expected="SAT" if ok else "UNSAT")
    graphs={
        "repeat":[["x0"],["Until",0,0]],
        "ordered":[["x0"],["x1"],["Until",0,1]],
        "swapped":[["x0"],["x1"],["Until",1,0]],
        "separate":[["x0"],["F",0],["F",0],["Until",1,2]],
        "shared":[["x0"],["F",0],["Until",1,1]],
        "virtual":[["x0"],["Neg",0],["Until",1,1],["F",2]]
    }
    for tag,g in graphs.items():
        if tag=="virtual":
            for op in ("F","Until"):
                add(tag+op,g,"fact { all u: Neg | u.l in Literal and root in "+op+" }",op=="F",False)
        elif tag in ("ordered","swapped"):
            for j in (0,1):
                text="one sig Until0 extends Until {}\nfact { root = Until0 Until0.l = x"+str(j)+" }"
                add(tag+str(j),g,text,j==g[-1][1],tag=="ordered",{"Until0":len(g)-1})
        else:
            for n in (1,2) if tag!="repeat" else (0,1):
                add(tag+str(n),g,"fact { #(F & childrenAndSelfOf[root]) = "+str(n)+" }",
                    sum(x[0]=="F" for x in g)==n)
    variants=["(all v: Neg | v.l in Literal and root in F) and root in F",
              "((all m: Neg | ((m.l in Literal) && (root in F)))) && (root in F)",
              "root in F and (all u: Neg | root in F /* } */ and u.l in Literal)",
              "root in F }\nfact { all w: Neg | w.l in Literal // and root in Neg\n and root in F",
              "root in F\n all q: Neg | q.l in Literal -- }\n && root in F"]
    for j,fragment in enumerate(variants):
        for i,g in enumerate(([["x0"]],[["x0"],["Neg",0]],[["x0"],["Neg",0],["F",1]])):
            add(f"rewrite{j}-{i}",g,"fact { "+fragment+" }",i==2,i==0)
    return rows


def main(kit,native,out):
    out.mkdir()
    jar=ROOT/"lib/AlloyMax-1.0.3.jar"
    rows=extra(out)
    (out/"jobs.txt").write_text("".join(f"{r['case']} {k} {r['expected']}\n" for k,r in rows.items()))
    commands=[["java","-Djava.awt.headless=true","-cp",str(jar),str(kit/"checks/Replay.java"),"jobs.txt"]]
    save(out/"commands.json",commands)
    with (out/"raw.log").open("w") as raw,(out/"java.log").open("w") as err:
        cp=subprocess.run(commands[0],stdout=raw,stderr=err,cwd=out)
    if cp.returncode:
        raise RuntimeError(f"native parsing or decision failure, see {out}/java.log")
    for line in (out/"raw.log").read_text().splitlines():
        _,key,_,actual=line.split()
        rows[key]["actual"]=actual
    original=json.loads((native/"graphs.json").read_bytes())
    assert len(original)==58
    cases={**original,**rows}
    jobs=[]
    for key,r in cases.items():
        request=(kit/"cases" if key in original else out)/(r["case"]+".json")
        jobs.append(dict(name=key,request=str(request),bindings=r.get("bindings",{}),graph=r["graph"]))
    save(out/"inputs.json",jobs)
    cp=os.pathsep.join([str(ROOT/x) for x in ("target/test-classes","target/classes",jar)]+[
        (ROOT/"target/runtime-classpath.txt").read_text().strip()])
    commands.append(["java","-cp",cp,"cmu.s3d.ltl.macro.search.RoundTwoGraphs","inputs.json","kotlin.json"])
    save(out/"commands.json",commands)
    subprocess.run(commands[1],cwd=out,check=True)
    results={}
    for j,k in zip(jobs,json.loads((out/"kotlin.json").read_bytes()),strict=True):
        key=j["name"]
        assert k["name"]==key
        p=Spec(Path(j["request"]))
        blank=copy(p)
        blank.rules=[]
        blank.hard=blank.names={}
        dag=[dict(op=op,args=children) for op,*children in j["graph"]]
        obs=dict(dag=dag,bindings=j["bindings"],objective=[len(dag)])
        py=verify(p,p.hi,obs,structural_only=True)
        fits=verify(blank,p.hi,dict(obs,bindings={}))
        r=cases[key]
        results[key]=dict(**r,python=py,pythonSample=fits,kotlin=k["structure"],kotlinSample=k["sample"],
                          agree=py==k["structure"]==(r["actual"]=="SAT") and fits==k["sample"]==r["sampleOK"])
    save(out/"comparison.json",results)
    bad=[k for k,r in results.items() if not r["agree"]]
    print(json.dumps(dict(original=len(original),additional=len(rows),mismatches=bad)))
    assert not bad and results["Q01-0.als"]["python"]!=results["Q02-0.als"]["python"]


if __name__=="__main__":
    a=argparse.ArgumentParser()
    for key in ("kit","native","out"):
        a.add_argument("--"+key,type=Path,required=True)
    args=a.parse_args()
    main(args.kit.resolve(),args.native.resolve(),args.out.resolve())
