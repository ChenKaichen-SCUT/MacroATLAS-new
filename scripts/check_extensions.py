#!/usr/bin/env python3
"""Reproducible small-domain differential suite. No external fixtures or answers are required."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import shlex
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"baselines/oracle"))
from extension_spec import Spec, OP
from extension_verify import verify

ENGINES = ["macro","atlas-b","tiny","smt"]
SIZE = dict(kind="min-size")


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def put(path, obj):
    path.write_text(json.dumps(obj,indent=2)+"\n",encoding="utf8")


def get(path):
    return json.loads(path.read_bytes())


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def example(folder, B, aps, positive, negative, ops, constraints, **extra):
    folder.mkdir(parents=True)
    trace = folder/"input.trace"
    header = [positive,negative,ops,f"[{B-aps}]","",constraints]
    trace.write_text("\n---\n".join(header)+"\n",encoding="utf8")
    request = folder/"request.json"
    put(request,dict(schema=1,B=B,trace=trace.name,**extra))
    return request


def seeded(folder, rng, i):
    B, aps = 2+i%4, 1+(i//4)%2
    op,unary = rng.choice([("Until","F"),("Until","X"),("And","Neg"),("Or","G"),("Imply","X")])
    if i%9==2:
        B,op,unary = max(3,B),"Until","F"
    u,v,w = op+str(rng.randint(0,49)), op+str(rng.randint(50,99)), unary+str(rng.randrange(999))
    pos,neg = ",".join(["1"]*aps),",".join(["0"]*aps)
    if i%9 not in (0,2,3):
        def lasso(start):
            # Vary loop entry, finite last-state stuttering, padding and cropping.
            tail = [",".join(str(rng.randrange(2)) for _ in range(rng.choice([1,aps,aps+1])))
                    for _ in range(rng.randint(0,2))]
            return ";".join([start,*tail])+"::"+str(rng.randrange(len(tail)+2))
        pos,neg = lasso(pos),lasso(neg)
    declaration = f"one sig {u} extends {op} {{}}"
    old = {v:op,w:unary}
    clauses = [f"root={u}" if i%3 else f"{u} in childrenAndSelfOf[root]"]
    if i%9==2:
        declaration += f"\none sig {v} extends {op} {{}}"
        del old[v]
        clauses += [f"{u}.l={v}",f"{u}.r={v}",f"{v}.l=x0",f"{v}.r=x0",
                    "all n: DAGNode | lone n.~(l+r)","#(Until & childrenAndSelfOf[root]) = 2"]
    else:
        target = rng.choice([op,unary])
        cmp = ["<",">","=",">=","<="][i%5]
        value = rng.randint(0,B+1)
        if i%9==0:
            cmp,value = "<=",B
        clauses.append(f"#({target} & childrenAndSelfOf[root]) {cmp} {value}")
        clauses.append(rng.choice([f"x0 in childrenOf[{u}]",f"{u}.l=x0",f"{u}.r=x{aps-1}"]))
        if i%4==1:
            clauses.append("no l & r")
        if i%4==3:
            clauses.append("all n: DAGNode - Literal | lone n.~(l+r)")
        if i%5==4:
            clauses.append(f"#({unary} & childrenAndSelfOf[root]) <= {B//2}")
    rng.shuffle(clauses)
    if i%2:
        body = "fact { "+" &&\n".join("("+c+")" if c.startswith("all ") else c for c in clauses)+" }\n"+declaration
    else:
        body = declaration+"\n"+" -- group\n".join("fact { "+c+" }" for c in clauses)
    ports = dict(kind="retain-ports",items=[[u,"L",v],[u,"R","x0"],[v,"R","x0"],[w,"C","x0"]])
    pairs = dict(kind="retain-pairs",items=[[u,"x0"],[u,"x0"],[u,v],[w,"x0"]])
    goals = [ports, pairs, dict(kind="max-count",op=unary), dict(kind="min-count",op=op)]
    rng.shuffle(goals)
    goals = goals[:i%5]+[SIZE]
    return example(folder,B,aps,pos,neg,OP[op]+","+OP[unary],body,optional=old,objectives=goals)


def invoke(req, out, engine, *flags, expected_exit=0):
    cmd = [sys.executable,"-B","scripts/solve_extensions.py","--request",str(req),"--engine",engine,
           "--output",str(out),*map(str,flags)]
    out.parent.mkdir(parents=True,exist_ok=True)
    with out.with_suffix(".log").open("w") as f:
        print(shlex.join(cmd),file=f,flush=True)
        code = subprocess.run(cmd,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,timeout=150).returncode
    require(code==expected_exit,f"{out} unexpected exit {code}")
    record = get(out/"result.json")
    require(record["requestSha256"]==sha(req) and record["traceSha256"]==sha(req.parent/get(req)["trace"]),out)
    require(record["engine"]==engine and record["fallback"] is False,out)
    return record


def inspect(req, out, engine):
    mode = "adaptive" if engine=="macro" else "full"
    r = invoke(req,out,engine,"--search",mode)
    p = Spec(req)
    require(r["status"] in ("OPTIMAL","UNSAT") and r["domain"]=="FULL_B",out)
    require(r["search"]==mode and 0<=r["b"]<=p.hi,out)
    last = r["b"]
    limits = list(range(last+1)) if mode=="adaptive" else [p.hi]
    require([x["b"] for x in r["rounds"]]==limits,out)
    for entry in r["rounds"]:
        k = entry["b"]
        d = get(out/entry["evidence"])
        require(d["B"]==d["costScope"]==p.B and d["slotCount"]>=1 and d["solverCalls"]>0,out)
        require(entry["objective"]==d["objective"] and entry["status"]==d["status"],out)
        if d["status"]=="OPTIMAL":
            require(d["verified"] and verify(p,k,d),out)
            require([x["locked"] for x in d["levels"]]==d["objective"] and all(x["exclusion"] for x in d["levels"]),out)
        else:
            require(d["status"]=="UNSAT" and d["dag"] is None and d["objective"] is None and d["bindings"]=={},out)
        if engine=="macro":
            require(entry["representation"]=="MACRO" and entry["sampleFibers"]<=entry["globalFibers"],out)
        if engine in ("macro","atlas-b"):
            require((out/f"round-{k}/query-0.als").is_file(),out)
        if engine=="smt":
            require((out/f"round-{k}/query-0.smt2").is_file(),out)
    require(d["objective"]==r["objective"] and d["status"]==r["status"] and last==limits[-1],out)
    if r["status"]=="OPTIMAL":
        require(r["verified"] and verify(p,last,r),out)
    if last < p.hi:
        v = r["objective"]
        require(v is not None and v[-1]<=last+2 and r["certificate"]==("SIZE_BOUND" if len(v)==1 else "PREFIX_BOUND"),out)
        require(all(x==(g.upper(p.B) if g.maximum else 0) for g,x in zip(p.goals,v[:-1])),out)
    else:
        require(r["certificate"]=="EXHAUSTED",out)
    return dict(status=r["status"],objective=r["objective"],backend=r["backend"],rounds=len(limits))


def compare(req, out, pool):
    results = list(pool.map(lambda engine: inspect(req,out/engine,engine),ENGINES))
    require(all((r["status"],r["objective"])==(results[0]["status"],results[0]["objective"]) for r in results),results)
    record = dict(zip(ENGINES,results))
    put(out/"comparison.json",record)
    return record


def replay(req):
    return [f"python3 scripts/solve_extensions.py --request {shlex.quote(str(req))} --engine {e} "
            f"--search {'adaptive' if e=='macro' else 'full'} --output \"$RUN/replay-{e}\"" for e in ENGINES]


def minimize(req, folder, pool, failure):
    """Delete redundant goals and facts, preserving well-formedness and the original mismatch."""
    obj = get(req)
    trace = (req.parent/obj["trace"]).read_text()
    index = 0
    while True:
        for sample, spec in ([(trace,dict(obj,objectives=obj["objectives"][:j]+obj["objectives"][j+1:]))
                             for j in range(len(obj["objectives"])-1)] +
                            [(trace.replace(line,""),obj) for line in trace.splitlines() if line.startswith("fact {")]):
            index += 1
            tmp = folder/str(index)
            tmp.mkdir(parents=True)
            (tmp/obj["trace"]).write_text(sample)
            put(tmp/"request.json",spec)
            try:
                Spec(tmp/"request.json")
            except ValueError:
                continue
            try:
                compare(tmp/"request.json",tmp/"results",pool)
            except Exception as exc:
                if type(exc)==type(failure):
                    req,trace,obj = tmp/"request.json",sample,spec
                    break
        else:
            return req


def boundaries(out):
    folder = out/"boundaries"
    folder.mkdir()
    req = ROOT/"examples/extensions/A04.json"
    # True omission of both flags. Previous binary cap of two would fail here.
    for strategy, k in [("default",None),("full",None)]+[("fixed",n) for n in [0,1,2,3,99]]:
        args = [] if strategy=="default" else ["--search",strategy]
        if k is not None:
            args += ["--b",k]
        r = invoke(req,folder/f"{strategy}-{k}","macro",*args)
        limit = 3 if k is None else min(k,3)
        require(r["b"]==limit and r["requestedBinaries"]==k,r)
        require(r["domain"]==("FULL_B" if k is None else "FIXED"),r)
        require(r["status"]==("UNSAT" if limit<3 else "OPTIMAL"),r)
        require(r["objective"]==(None if limit<3 else [4]),r)
        require([x["b"] for x in r["rounds"]]==(list(range(4)) if strategy=="default" else [limit]),r)
    for engine in ("macro","smt"):
        r = invoke(req,folder/(engine+"-timeout"),engine,"--timeout-ms","1",expected_exit=1)
        require(r["status"]=="TIMEOUT" and not r.get("certificate") and not r["verified"],r)
    r = invoke(req,folder/"mixed","macro","--search","full","--b","1")
    require(r["status"]=="INVALID_INPUT",r)
    cp = os.pathsep.join(["target/classes","lib/AlloyMax-1.0.3.jar",
                          (ROOT/"target/runtime-classpath.txt").read_text().strip()])
    for main,args in [("app.CLIKt",["--macro","force","--macro-debug",folder/"cli","-f"]),
                      ("experiment.ExperimentMain",["--mode","macro","--output",folder/"experiment","--file"])]:
        cmd = ["java","-cp",cp,"cmu.s3d.ltl."+main,*map(str,args),str(req.with_suffix(".trace"))]
        with (folder/(main+".log")).open("w") as f:
            subprocess.run(cmd,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=150)
        r = get(args[-2]/"result.json")
        require(r["search"]=="adaptive" and r["solverStatus"]=="OPTIMAL" and not r["fallback"] and
                r["binaryUsed"]==3 and r["domain"]=="FULL_B" and len(r["rounds"])==4,r)
    return 12


def profiles(out, pool):
    """Small synthetic combinations of legacy shapes with new count clauses."""
    bools = "all n: DAGNode | n in (Literal + Neg + And + Or) all n: Neg | n.l in Literal"
    prop = "all n: DAGNode | n in (Literal + Neg + And + Or + Imply)"
    global_prop = "root in G all n: childrenAndSelfOf[root.l] | n in (Literal + Neg + And + Or + Imply)"
    outer = "root in G root.l in Imply root.l.r in F"
    shape = "all n: childrenAndSelfOf[root.l.l] + childrenAndSelfOf[root.l.r.l] | n in (Literal + Neg + And + Or + Imply)"
    disjoint = "all n: root.*(l+r) | (n.l.*(l+r) & n.r.*(l+r) & Literal) = none"
    robot = """one sig F0 extends F {} one sig F1 extends F {} one sig And0 extends And {}
        fact { maxsome[2] subDAG[root] & (And0->F0 + F0->x0 + And0->F1 + F1->x1)
        all n: DAGNode - Literal | lone n.~(l+r) no l & r root in And all n: Neg | n.l in Literal }"""
    weak = """fact { root = G0 all imply: Imply {
        all n: childrenOf[imply] | n in (Literal + And + Or + Neg)
        all n: childrenOf[imply] & Neg | n.l in Literal
        all n: childrenAndSelfOf[imply.l] & Or | no childrenOf[n] & And
        all n: childrenAndSelfOf[imply.r] & And | no childrenOf[n] & Or } }
        one sig G0 extends G {} { l = Imply0 } one sig Imply0 extends Imply {}
        fact { Imply0.l = x0 or (Imply0.l in And and Imply0.l.l = x0)
               Imply0.r = x1 or (Imply0.r in Or and Imply0.r.l = x1) }"""
    cases = [
        ("cnf",3,"!,&,|,U",f"fact {{ {bools} all n: Or | no childrenOf[n] & And }}","And",1,"0,0",[2]),
        ("dnf",3,"!,&,|,U",f"fact {{ {bools} all n: And | no childrenOf[n] & Or }}","Until",1,"0,0",None),
        ("prop",3,"!,&,|,->,U",f"fact {{ {prop} }}","Until",1,"0,0",None),
        ("global",3,"G,!,&,|,->,U",f"fact {{ {global_prop} }}","G",1,"0,0",[2]),
        ("response",5,"G,F,!,&,|,->",f"fact {{ {outer} {shape} }}","F",1,"1,0",[5]),
        ("disjoint",4,"G,&,U",f"fact {{ root in G x0 in root.*(l+r) x1 in root.*(l+r) {disjoint} }}","And",1,"0,0",[4]),
        # The old APs are soft. And(x0,F(x0)) uses distinct children and retains two pairs.
        ("robot",4,"F,!,&",robot,"F",1,"0,0",[2,3]),
        ("robot-both",4,"F,!,&",robot+" fact { x0 in root.*(l+r) x1 in root.*(l+r) }","F",1,"0,0",[2,4]),
        ("weak",4,"G,!,&,|,->",weak,"Imply",1,"1,0",[4]),
        ("voting",3,"G,!,U","fact { root in G all n: Neg | n.l in Literal }","G",2,"0,0",[3]),
        ("same-fiber",4,"!,&","fact { root in And no l & r all n: Neg | n.l in Literal }","Neg",2,"1,1",[4]),
    ]
    for tag,B,ops,body,op,value,neg,expected in cases:
        folder = out/"profiles"/tag
        req = example(folder,B,2,"0,0" if tag=="same-fiber" else "1,1",neg,ops,
                      body+f"\nfact {{ #({op} & childrenAndSelfOf[root]) = {value} }}")
        d = compare(req,folder,pool)
        require(d["tiny"]["objective"]==expected,(tag,d))
    return len(cases)


def invalid(out, pool):
    cases = [
        ("fact { root in F some n: F | n.l = x0 }","UNSUPPORTED",{}),
        ("one sig F5 extends F {} fact { x0 in root.*(l+r) }","UNSUPPORTED",{}),
        ("fact { x8 in root.*(l+r) }","INVALID_INPUT",{}),
        ("fact { root=F0 }","INVALID_INPUT",dict(optional={"F0":"F"})),
        ("fact { all n: Neg | n.l in Literal }","INVALID_INPUT",{}),
        ("fact { root in F and }","INVALID_INPUT",{}),
        ("fact { root in F }","INVALID_INPUT",dict(extra=1)),
        ("fact { root in F }","INVALID_INPUT",dict(objectives=[])),
        ("one sig F0 extends F {} fact { root=F0 maxsome[2] subDAG[root] & (F0->x0) }",
         "INVALID_INPUT",dict(objectives=[SIZE])),
        ("fact { root in F }","INVALID_INPUT",{}),
        ("fact { root in F }","INVALID_INPUT",{}),
        ("fact { root in F }","INVALID_INPUT",{}),
    ]
    jobs = []
    for i,(hard,status,extra) in enumerate(cases):
        path = example(out/"invalid"/str(i),3,1,"2" if i==9 else "1","0","F,U",hard,**extra)
        if i==10:
            path.write_text(path.read_text().replace('"B": 3','"B": 3, "B": 3'))
        if i==11:
            put(path,dict(get(path),B=4))
        jobs.extend((path,engine,status) for engine in ("macro","smt"))
    def check(job):
        path,engine,status = job
        r = invoke(path,path.parent/engine,engine)
        require(r["status"]==status and r["diagnostic"] and r["objective"] is None and r["dag"] is None,r)
    list(pool.map(check,jobs))
    return len(jobs)


def contracts(out):
    # Rerun the actual fault-injection, BFS and manifest tests from this build.
    cmd = ["mvn","-B","-ntp","-s","scripts/maven-settings.xml","-Dtest=ExtensionContractsTest",
           "org.apache.maven.plugins:maven-surefire-plugin:2.22.2:test"]
    with (out/"jvm.log").open("w") as f:
        subprocess.run(cmd,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,check=True)
    xml = ROOT/"target/surefire-reports/TEST-cmu.s3d.ltl.macro.search.ExtensionContractsTest.xml"
    suite = ET.fromstring(xml.read_bytes())
    require(int(suite.attrib["tests"])>=8 and all(int(suite.attrib[k])==0 for k in ("errors","skipped","failures")),xml)
    (out/xml.name).write_bytes(xml.read_bytes())
    with (out/"python.log").open("w") as f:
        subprocess.run([sys.executable,"-B","-m","unittest","discover","-s","baselines/oracle","-p",
                        "test_extensions.py","-v"],cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,check=True)
    log = (out/"python.log").read_text()
    require(log.strip().endswith("OK") and log.count(" ... ok")>=6,log)
    return dict(jvm=int(suite.attrib["tests"]),python=log.count(" ... ok"))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output",type=Path,required=True,help="fresh evidence directory")
    ap.add_argument("--seed",type=int,default=21267)
    args = ap.parse_args()
    out = args.output.resolve()
    if any(ROOT/d in (out,*out.parents) for d in ("datasets","results")):
        ap.error("frozen directory")
    out.mkdir(parents=True)
    rng = random.Random(args.seed)
    counts = dict(seed=args.seed,status="PENDING",comparisons=0,optimal=0,unsat=0)
    put(out/"summary.json",counts)
    with ThreadPoolExecutor(max_workers=4) as pool:
        for i in range(36):
            folder = out/f"case-{i:02d}"
            req = seeded(folder,rng,i)
            try:
                record = compare(req,folder,pool)
            except Exception as failure:
                counts.update(status="FAIL",case=i,diagnostic=str(failure),commands=replay(req))
                put(out/"summary.json",counts)
                small = minimize(req,folder/"reduction",pool,failure)
                put(folder/"counterexample.json",dict(seed=args.seed,index=i,request=str(small),replay=replay(small)))
                raise
            counts[record["tiny"]["status"].lower()]+=1
            counts["comparisons"]+=1
            print(i,record["tiny"]["status"],record["tiny"]["objective"],flush=True)
        require(counts["optimal"]>0 and counts["unsat"]>0,counts)
        counts["combinedProfiles"] = profiles(out,pool)
        counts["boundaries"] = boundaries(out)
        counts["invalidOrUnsupported"] = invalid(out,pool)
    counts["contracts"] = contracts(out)
    counts.update(status="PASS",differentialCalls=4*counts["comparisons"],discrepancies=0)
    put(out/"summary.json",counts)
    print(json.dumps(counts))


if __name__=="__main__":
    main()
