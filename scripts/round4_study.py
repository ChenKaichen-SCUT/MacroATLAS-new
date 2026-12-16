"""Small constrained correctness study. Every generated input is enumerated."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import itertools
import json
import os
import random
import re
import subprocess
import sys

from verify_source_certificate import Source, need, same, verify, read, GB, RH
from round3_graphs import native, scores, witness_truth

ROOT = Path(__file__).resolve().parents[1]
JAR = ROOT/"lib/AlloyMax-1.0.3.jar"
G = "childrenAndSelfOf[root.l]"
R = "childrenAndSelfOf[root.l.l] + childrenAndSelfOf[root.l.r.l]"
P = "v in (Literal + Neg + And + Or + Imply)"
SIZE = {"kind":"min-size"}
SEEDS = (440117, 921449)


def save(path,x):
    path.write_text(json.dumps(x,ensure_ascii=False,indent=2)+"\n",encoding="utf8")


def run(command,log,cwd=ROOT):
    cmd = list(map(str,command))
    with log.open("w") as f:
        print(json.dumps(cmd),file=f,flush=True)
        rc = subprocess.call(cmd,cwd=cwd,stdout=f,stderr=subprocess.STDOUT,timeout=240)
        print("exit",rc,file=f)
    need(rc==0,"failed",log)


def generate(out):
    out.mkdir()
    def put(tag,program,B=3,ops="F,U",pos="1::0",neg="0::0",win=False,**extra):
        n = pos.split(";")[0].split("::")[0].count(",")+1
        raw = "\n---\n".join((pos,neg,ops,f"[{B-n}]","",program))+"\n"
        if win:
            raw = raw.replace("\n","\r\n")
        (out/(tag+".trace")).write_bytes(raw.encode())
        save(out/(tag+".json"),dict(schema=1,trace=tag+".trace",B=B,**extra))
    # Cross all relations, thresholds and two subtree domains. The sample
    # generator is bounded in advance, including its multi-AP subfamily.
    for side,seed in enumerate(SEEDS):
        rng = random.Random(seed)
        domain = [G,R][side]
        for i in range(30):
            b = 2+(i%3!=0)
            op = ["=","<","<=",">",">="][i%5]
            value = ["0","1",str(b),str(b+1),"9"*5100,"0001"][i//5]
            term = f"#(F & childrenAndSelfOf[root]) {op} {value}"
            root = rng.choice(["root in F","root in Until",""])
            body = term+(" && root in F" if i%6==1 else "")
            cond = f"all x: {domain} | ({body})"
            facts = ["fact { "+cond+" }"]
            if root:
                facts.insert(i%2,"fact { "+root+" }")
            pos,neg = rng.choice([("1::0","0::0"),("0;1::1","0::0"),("1;0::1","0::0")])
            if i%7==0:
                pos,neg = "1,0;0,1::1","0,0::0"
            goals = [dict(kind=rng.choice(["min-count","max-count"]),op=rng.choice(["F","Until"])),SIZE]
            put(f"seed{seed}-{i:02d}","\n".join(facts),b,pos=pos,neg=neg,objectives=goals)
    alphabet = "!,&,|,->,F"
    for d,domain in enumerate((G,R)):
        put(f"dependent{d}",f"fact {{ all v: {domain} | {P} }}",ops=alphabet)
        put(f"mixed{d}",f"fact {{ all v: {domain} | ({P}) && (root in F) }}",ops=alphabet)
    cycle = "\n".join("fact { all t: "+op+" | #("+next_op+" & childrenAndSelfOf[root]) >= 1 }"
                      for op,next_op in [("X","G"),("G","F"),("F","X")])
    for i,base in enumerate(("", "fact { root in F }", "fact { #(F & childrenAndSelfOf[root]) >= 1 }")):
        put("cycle"+str(i),base+"\n"+cycle+"\nfact { all t: "+G+" | root in F }",ops="F,G,X")
    forms = [
        f"fact {{ (all v: {G} | root in F) && (all v: {R} | root in F) }}",
        f"fact {{ (all z: {R} | (root in F)) and (all a: {G} | (root in F)) }}",
        f"/*中文 🛰*/ fact {{ all a: {G} | root // 跨行 😀\n in F }} fact {{ all a: {R} | root in F }}",
        f"fact {{ all v: {G} | root in F all v: {G} | root in F all v: {R} | root in F }}"]
    for i,raw in enumerate(forms):
        put("alpha"+str(i),raw,win=i==2)
    put("move",forms[0]+" fact { root in F }")
    put("chain",f"fact {{ root in F all u: {G} | #(Until & childrenAndSelfOf[root]) >= 1 }}\n"
        "fact { all v: Until | #(F & childrenAndSelfOf[root]) >= 1 }")
    put("path",f"fact {{ root.l in Imply root.l.r in F root in G all v: {R} | root in G }}",ops="G,->,F")
    put("names","""one sig Until0 extends Until {}
fact { root=Until0 x0 in childrenOf[Until0] }"""+
        f"\nfact {{ all v: {G} | root in Until all v: {R} | #(Until & childrenAndSelfOf[root]) >= 2 }}",
        4,pos="1,1;1,0::1",neg="0,0::0",optional={"Until1":"Until","F0":"F"},
        objectives=[dict(kind="retain-pairs",items=[["Until0","Until1"],["Until0","Until1"]]),
                    dict(kind="retain-ports",items=[["Until0","L","Until1"],["Until0","R","Until1"],["F0","C","x0"]]),
                    dict(kind="min-count",op="F"),dict(kind="max-count",op="Until"),SIZE])
    put("protected",f"""one sig F0 extends F {{}}
one sig Until0 extends Until {{}}
fact {{ root=Until0 Until0.l=F0 Until0.r=F0 F0.l=x0
all v: {R} | #(F & childrenAndSelfOf[root]) = 1 }}""",3,pos="0;1::1")
    put("private",f"""fact {{ root in Until #(F & childrenAndSelfOf[root]) = 1
all v: {R} | #(F & childrenAndSelfOf[root]) > 1 }}""",3)
    put("noop",f"fact {{ all v: {G} | #(F & childrenAndSelfOf[root]) <= 2 }}",3,
        objectives=[dict(kind="retain-pairs",items=[["F0","x0"]]),SIZE],optional={"F0":"F"})
    # A soft self edge cannot be attained. It forces a genuine negative delta.
    put("inherit",f"fact {{ all v: {G} | #(F & childrenAndSelfOf[root]) >= 0 }}",3,
        objectives=[dict(kind="retain-pairs",items=[["F0","F0"]]),SIZE],optional={"F0":"F"})
    put("unseeded",f"fact {{ all v: {G} | root in F }}")
    put("seeded",f"fact {{ root in F all v: {G} | root in F }}")
    put("badUnicode",f"/* 🛰 中文 */ fact {{ all v: {G} | root in Bad }}",win=True)
    put("finite",forms[0],pos="1::1")
    put("badLoop",forms[0],pos="1::2")
    put("badParen",forms[0].replace("F)","F",1))
    put("badCapture",f"fact {{ all root: {G} | root in F }}")
    put("badProfile","fact { all x: F | root in G root.l in Imply root.l.r in F }",ops="F,->,G")
    put("badDecl","one sig F0 extends F {} one sig F0 extends F {} fact { root=F0 }")
    put("badJson",forms[0])
    p = out/"badJson.json"
    p.write_text(p.read_text().replace('"B":','"B": 3, "B":'))


def direct(out,kit):
    folder=out/"native"
    folder.mkdir()
    rows,results,models = {},{},{}
    rejected = []
    flags = set()
    for req in sorted((out/"cases").glob("*.json")):
        try:
            s = Source(req)
        except ValueError:
            need(req.stem.startswith("bad"),"unexpected parse rejection",req)
            rejected.append(req.stem)
            continue
        need(not req.stem.startswith("bad"),"invalid case accepted")
        pool=list(s.enumerate())
        opt = [s.optimum(pool,b) for b in range(s.hi+1)]
        raw = s.text
        # Alloy integers have finite precision. T06 licenses only this
        # natural threshold transformation before the independent ground run.
        converted = re.sub(r"(?<=[<>=] )\d{3,}",lambda m:str(s.B+1) if len(m[0].lstrip("0"))>10
                            else str(min(s.B+1,int(m[0]))),raw)
        for i,(graph,binding,(ok,fit,vec,k)) in enumerate(pool):
            tag=f"{req.stem}-{i}"
            active = [int(len(graph)>1), int(len(graph)>1 and len(graph[graph[-1][1]])>1)]
            flags.add(tuple(active))
            source = converted
            for name in binding.keys() & s.optional.keys():
                source = "one sig "+name+" extends "+s.names[name]+" {}\n"+source
            model = native(graph,binding,source)
            key = models.setdefault(model,tag+".als")
            pos,neg = req.with_suffix(".trace").read_text().split("---")[:2]
            def unfold(text):
                states,j=text.strip().split("::")
                return states+"::"+str(min(int(j),states.count(";")))
            same(fit,witness_truth(graph,unfold(pos)) and not witness_truth(graph,unfold(neg)),"independent sample")
            same(scores(graph,binding,s.goals),vec,"independent vector")
            rows[tag]=dict(model=key,structure=ok,fit=fit,vector=vec,k=k,graph=graph,names=binding,flags=active)
        results[req.stem] = dict(prefix=opt,assignments=len(pool),decimalAdaptation=converted!=raw)
    same(sorted(flags),[(0,0),(1,0),(1,1)],"activity combinations")
    need(len([k for k in results if k.startswith("seed") and "-" in k])>=60 and len(rejected)==7,"coverage")
    for i in range(1,4):
        same(results["alpha0"],results["alpha"+str(i)],"metamorphic")
    need(results["alpha0"]!=results["move"],"binder movement")
    for k,v in models.items():
        (folder/v).write_text(k,encoding="utf8")
    (folder/"jobs.txt").write_text("\n".join(models.values())+"\n")
    save(out/"rows.json",rows)
    save(out/"truth.json",results)
    run(["java","-Xmx1600m","-cp",JAR,kit/"Native.java","jobs.txt"],folder/"native.log",folder)
    answers=dict(l.split() for l in (folder/"native.log").read_text().splitlines() if ".als " in l)
    need(answers.keys()==set(models.values()),"native coverage")
    failures = {tag:v for tag,v in rows.items() if answers[v["model"]]!=("SAT" if v["structure"] else "UNSAT")}
    save(out/"counterexamples.json",sorted(failures.items(),key=lambda item:len(item[1]["graph"])))
    need(not failures,"native discrepancy",list(failures)[:3])
    summary=dict(generator=1,seeds=SEEDS,valid=len(results),invalid=rejected,objects=len(rows),models=len(answers),
                 feasible=sum(v["prefix"][-1] is not None for v in results.values()))
    save(out/"generation.json",summary)
    return results

def batch(out,kit,r3,jobs):
    folder=out/"run"
    folder.mkdir()
    commands=[]
    def add(tag,req,eng="macro",mode="guided",*args):
        commands.append((tag,req,eng,mode,*args))
    for req in sorted((out/"cases").glob("*.json")):
        for eng in ("macro","tiny","atlas-b","smt"):
            add(req.stem+"-"+eng,req,eng,"guided" if eng=="macro" else "full")
    for name in ("GB2","R03","R05","L08","M04","T26"):
        req=(r3 if name=="T26" else kit)/"cases"/(name+".json")
        s=Source(req)
        for sample in ("on","off"):
            for mode in ("adaptive","full"):
                add(f"{name}-{mode}-{sample}",req,"macro",mode,"--sample-quotient",sample)
            for b in range(s.hi+1):
                add(f"{name}-b{b}-{sample}",req,"macro","fixed","--b",str(b),"--sample-quotient",sample)
            for reuse,stop in itertools.product(("off","catalog","delta","both"),("classic","enhanced")):
                add(f"{name}-{reuse}-{stop}-{sample}",req,"macro","guided","--sample-quotient",sample,
                    "--reuse",reuse,"--stop-rule",stop)
        for session in ("fresh","incremental"):
            add(name+"-"+session,req,"smt","adaptive","--smt-session",session)
    save(out/"plan.json",[[tag,str(req),*rest] for tag,req,*rest in commands])

    def solve(cmd):
        tag,req,engine,mode,*opts=cmd
        d=folder/tag
        run([sys.executable,"-B","scripts/solve_extensions.py","--request",req,"--output",d,
             "--engine",engine,"--search",mode,*opts],folder/(tag+".log"))
        c=verify(req,d,True)
        r=read(d/"result.json")
        need((r["status"] in ("INVALID_INPUT","UNSUPPORTED"))==req.stem.startswith("bad"),"unexpected input status")
        return tag,dict(status=r["status"],objective=r.get("objective"),**c)
    with ThreadPoolExecutor(jobs) as pool:
        report=dict(pool.map(solve,commands))
    save(out/"report.json",report)
    for i in range(3):
        data=read(folder/f"cycle{i}-macro"/"analysis.json")
        labels={step["fact"] for step in data["derivations"]}
        need(({f"A:{op}" for op in ("X","G","F")}&labels)==(set() if i==0 else {"A:X","A:G","A:F"}),"cycle")
    for tag,goal in [("path","A:ResponseHoles"),("chain","A:Until"),("seeded","A:GlobalBody")]:
        need(goal in {z["id"] for z in read(folder/(tag+"-macro")/"analysis.json")["derivations"]},"positive proof")
    for name in ("M04","L08","T26","inherit"):
        directory=folder/(name+"-both-enhanced-on" if name!="inherit" else "inherit-macro")
        qs=[json.loads(l) for f in directory.glob("round-*/queries.jsonl") for l in f.read_bytes().splitlines()]
        need(any(q["kind"]=="DELTA" and q["status"]==("UNSAT" if name=="inherit" else "SAT") for q in qs),
             "delta not exercised",name)
    print(json.dumps(dict(calls=len(report),decisions=sum(x["decisions"] for x in report.values()))))


def entries(out,kit):
    out.mkdir()
    cp=os.pathsep.join(["target/classes","target/test-classes",str(JAR),
                        (ROOT/"target/runtime-classpath.txt").read_text().strip()])
    main = ["java","-Djava.library.path=./lib","-cp",cp]
    summary,models={},{}
    for name in ("GB2","RH2","R03","OK1"):
        req=kit/"cases"/(name+".json")
        file=req.with_suffix(".trace")
        # A .trace invocation has its own default objective. Check the full
        # JSON vector separately in batch() and explicitly archive this request.
        raw=out/(name+".json")
        save(raw,dict(schema=1,B=read(req)["B"],trace=file.name))
        (out/file.name).write_bytes(file.read_bytes())
        s=Source(raw)
        best=s.optimum(list(s.enumerate()),0)
        for mode in ("auto","force","macro","atlas-b","emit-macro","emit-atlas-b"):
            tag=name+"-"+mode
            dst=out/tag
            if mode in ("auto","force"):
                cmd=main+["cmu.s3d.ltl.app.CLIKt","--_run",file,"--macro",mode,
                          "--macro-max-binary","0","--macro-debug",dst]
            else:
                emit=mode.startswith("emit-")
                cmd=main+["cmu.s3d.ltl.experiment.ExperimentMain","--mode","emit-scope" if emit else mode,
                          "--file",file,"--B",str(s.B),"--b","0","--output",dst]
                if emit:
                    cmd+=["--variant",mode[5:],"--scope","1"]
                    models[tag+"/model.als"]="SAT" if best==[1] else "UNSAT"
            run(cmd,out/(tag+".log"))
            if mode.startswith("emit-"):
                continue
            r=read(dst/"result.json")
            v=r.get("objective") or [r.get("objectiveSecondary")]
            need(r.get("solverStatus",r.get("status")) in ("SAT","OPTIMAL") and v==best and not r.get("fallback"),"route",tag,r)
            summary[tag]=v
    (out/"models.txt").write_text("\n".join(models)+"\n")
    run(["java","-cp",JAR,kit/"Native.java","models.txt"],out/"emissions.log",out)
    same(dict(l.split() for l in (out/"emissions.log").read_text().splitlines() if ".als " in l),models,"exports")
    save(out/"summary.json",dict(routes=summary,models=models))


if __name__=="__main__":
    out,kit,r3=map(lambda s:Path(s).resolve(),sys.argv[1:4])
    out.mkdir()
    generate(out/"cases")
    print(direct(out,kit).keys(),flush=True)
    batch(out,kit,r3,int(sys.argv[4]))
    entries(out/"entries",kit)
