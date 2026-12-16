"""Balanced correctness matrix, all prefixes and full query replay."""
from collections import Counter
from itertools import product
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from .source import sha, check, scope, read as parse, Invalid
from .model import ROOT, same, read, action
from . import cases,attacks,certificate
from release.search import solve, dump, config, append, Alloy, SMT
import verify_source_certificate as l4

ENGINES=("macro","atlas-b","smt","tiny")


def plan(kit,dst,created):
    fixed=sorted(kit.glob("*/cases/*.json"))
    check(len(fixed)==29 and len({f.stem for f in fixed})==29,"cases")
    data={f.stem:f for f in fixed}
    data.update({name:dst/(name+".json") for name in created})
    for name,f in data.items():
        check(not f.is_symlink() and not f.with_suffix(".trace").is_symlink(),"paths")
        # A malformed constrained program remains a negative control.
        check(f.with_suffix(".trace").read_bytes().split(b"---",5)[5].strip(),"empty constraint")
        for en in ENGINES:
            yield name+"-"+en,f,config(en,"guided" if en=="macro" else "full")
        if name in created and created[name]!="decide": continue
        try: p=parse(f)
        except Invalid:
            check(name not in created,"unexpected parser error")
            continue
        check(p["facts"],"constraint")
        if name not in created or name.startswith("seed") or name in ("dense","nested","improve","inherit","stop","empty-prefix"):
            yield name+"-full",f,config(search="full")
            yield name+"-adaptive",f,config()
            for b in range(max(p["B"]-1,scope(p,p["B"])[0]-p["n"])+1):
                for en in ENGINES:
                    yield name+"-"+en+f"-b{b}",f,config(en,"fixed",b=b)
    for k in ("equality","neq","eq-guard","eq-outside","macro","frequency","adjacency","hybrid","word1","word2","word3","word4","word5","shape9","u-block","S07"):
        for a,b in product(("on","off"),repeat=2):
            if a==b=="on": continue
            yield k+"-"+a+"-"+b,data[k],config(search="guided",firstQuotient=a,sampleQuotient=b)
    for k in ("improve","inherit","empty-prefix","stop"):
        for a,b,c in product(("off","catalog","delta","both"),("classic","enhanced"),(1,2)):
            if (a,b,c)==("both","enhanced",1): continue
            yield f"{k}-{a}-{b}-{c}",data[k],config(search="guided",reuse=a,stopRule=b,stride=c)
        yield k+"-incremental",data[k],config("smt","adaptive",smtSession="incremental")
        yield k+"-matched",data[k],config("atlas-b","adaptive")
    for en in ENGINES:
        for k in ("E0","E1"):
            yield k+"-paper-"+en,data[k],config(en,"full","atlas-paper-cost")
        for k in ("S04","S05","B0","B2","R0","S10"):
            yield k+"-first-"+en,data[k],config(en,"adaptive",scopePolicy="first-sat")
        for k in ("E0","M0","nodflt","signed","rank-c","display","ap-only"):
            yield k+"-any-"+en,data[k],config(en,"full",findAny=True)
        for k in ("display","display-miss"):
            yield k+"-expected-"+en,data[k],config(en,"adaptive",expected=True)
    # All entry transports are also invoked out of process.
    for name in ("CLI","ExperimentMain","ExtensionMain","extensions","solve"):
        for k in ("M0","M1"):
            yield k+"-via-"+name,data[k],config("smt","full") if name=="extensions" else config(search="guided")
    yield "direct",data["hybrid"].with_suffix(".trace"),config(search="guided")


def invoke(root,tag,args):
    args=[str(s) for s in args]
    log=root/(tag+".log")
    append(root/"external.jsonl",dict(run=tag,argv=args,stage="start"))
    with log.open("wb") as handle:
        run=subprocess.run(args,cwd=ROOT,stdout=handle,stderr=subprocess.STDOUT)
    append(root/"external.jsonl",dict(run=tag,status=run.returncode,stage="finish"))
    run.check_returncode()


def via(root,tag,f,d,opts):
    route=tag.partition("-via-")[2]
    if route in ("solve","extensions",""):
        entry=[sys.executable,"-B","baselines/oracle/extensions.py" if route=="extensions" else "scripts/solve_extensions.py"]
    else:
        cls=dict(CLI="app.CLIKt",ExtensionMain="extensions.ExtensionMain",ExperimentMain="experiment.ExperimentMain")[route]
        cp=os.pathsep.join(["target/classes","lib/AlloyMax-1.0.3.jar",(ROOT/"target/runtime-classpath.txt").read_text().strip()])
        entry=["java","-cp",cp,"cmu.s3d.ltl."+cls]
    invocation=["--request",f,"--semantics",opts["semantics"],"--scope-policy","final-scope",
                "--engine",opts["engine"],"--search",opts["search"],"--output",d]
    if opts["engine"]=="macro":
        invocation+=["--reuse","both","--stop-rule","enhanced","--sample-quotient","on"]
    invoke(root,tag,entry+invocation)
    return read(d/"result.json")


def record(row,report,f,d,out):
    fields="caseId semantics sourceHash scopePolicy scopeSequence effectiveScope engine representation b status objective witness backend actualCalls completedCalls controlCalls certificate lastRoundCalls compileNs translateNs solveNs verifyNs elapsedNs"
    ret={k:row.get(k) for k in fields.split()}
    trace=f.with_suffix(".trace")
    ret.update(sourceHash=sha(trace.read_bytes()),proofLevel=report["proofLevel"],evidencePath=d.relative_to(out).as_posix(),
               checked=report,configuration=row["options"])
    return ret


def rollup(rows,results):
    counts=Counter()
    status=Counter()
    delta=Counter()
    for r in rows.values():
        status[r["status"]]+=1
        delta.update(r["checked"].get("deltas",[]))
        for key in ["actualCalls","completedCalls","controlCalls","lastRoundCalls"]:
            counts[key]+=r[key]
        for key in ("models","replayed"):
            counts[key]+=r["checked"].get(key,0)
        counts[r["engine"]]+=1
    check(status.keys()<=set("INVALID_INPUT UNSUPPORTED OPTIMAL SAT UNSAT".split()) and
          delta["IMPROVE"]>0 and delta["INHERIT"]>0 and counts["models"]==counts["replayed"],"coverage")
    def result(k): return read(results/k/"result.json")
    def book(k): return read(next((results/(k+"-macro")).rglob("representative-proof.json")))
    same(result("equality-macro")["formula"],"F(G(x0))","head alone loses the legal graph")
    check(book("macro")["raw"]>book("macro")["globalCount"]>book("macro")["sampleCount"],"quotients")
    check(book("frequency")["sampleCount"]>book("macro")["sampleCount"],"refinement")
    check(book("adjacency")["raw"]==3 and result("adjacency-macro")["regions"]["private"]==0,"explicit")
    hybrid=result("hybrid-macro")["regions"]
    check(hybrid["private"]==2 and hybrid["crossings"] and hybrid["explicit"],"mixed")
    check(result("u-block-macro")["regions"]["private"]==2,"strong until macro")
    check(result("dense-macro")["Eall"]>result("dense-macro")["Vall"],"cost cap")
    check(result("stop-macro")["certificate"]=="BOUND","bound")
    for engine in ENGINES:
        same(result("ports-"+engine)["objective"],[2,1,2,1],"ordered roles")
        for k in ("E0","E1"):
            same(result(k+"-paper-"+engine)["objective"],[0],"paper")
        same(result("S04-first-"+engine)["objective"],[2,2],"first stopping point")
        same(result("display-expected-"+engine)["expectation"]["status"],"HIT","display")
        same(result("display-miss-expected-"+engine)["expectation"]["status"],"EXHAUSTED","display")
    for first,second in [("ast-30","ast-31"),("ast-32","ast-33"),("word1","word3")]:
        same(result(first+"-macro")["objective"],result(second+"-macro")["objective"],"metamorphic")
    for shape,eq in [([(1,0)],True),([(2,0)],False)]:
        same(action(("X",),shape)==action(("X","X"),shape),eq,"arbitrary vectors")
    keys=[read(next((results/(k+"-macro")).rglob("observation-plan.json")))["keyHash"]
          for k in ("word1","word2","word3","word4","word5")]
    check(len(set(keys))==5,"cache scope")
    return dict(totals=dict(counts),status=dict(status),delta=dict(delta),runs=len(rows))


def suite(kit,out):
    out.mkdir()
    src=out/"inputs"
    created=cases.emit(src)
    dump(out/"generated.json",created)
    pairs=out/"pairs"
    pairs.mkdir()
    fixed=cases.paired(pairs)
    dump(out/"fixed.json",fixed)
    work=list(plan(kit,src,created))
    check(len(set(t for t,_,_ in work))==len(work),"unique jobs")
    gold=read(kit/"expected-release.json")
    same(sorted(gold),sorted(f.stem for f in kit.glob("*/cases/*.json")),"truth inventory")
    inputs={f.stem:f for _,f,_ in work if f.suffix==".json"}
    dump(out/"schedule.json",[dict(tag=t,case=f.name,config=o) for t,f,o in work])
    d=out/"run"
    d.mkdir()
    trans=out/"entries"
    trans.mkdir()
    original=Alloy(out/"alloy.log")
    replay_worker=Alloy(out/"replay.log")
    records={}
    links={}
    checks={}
    def replay(file,expected=None):
        filetag=file.relative_to(out).as_posix()
        append(out/"replay.jsonl",dict(file=filetag,event="start",sha=sha(file.read_bytes())))
        r=(SMT(False) if file.suffix==".smt2" else replay_worker).execute(file,time.monotonic()+120)
        append(out/"replay.jsonl",dict(file=filetag,event="end",expected=expected,**r))
        if expected: same(r["status"],expected,filetag)
    try:
        for i,(tag,f,opts) in enumerate(work):
            if i%50==0: print("release",i,len(work),tag,flush=True)
            run=d/tag
            links[tag]=(f,run,opts)
            key=f.stem
            if key not in checks and created.get(key,"decide")=="decide" and gold.get(key,{}).get("status")!="INVALID_INPUT":
                checks[key]=cases.cross(f,out)
            if "-via-" in tag or tag=="direct":
                r=via(trans,tag,f,run,opts)
            else:
                r=solve(f,run,opts,worker=original)
            checked=certificate.verify(f,run,True,config=opts,replay=replay)
            if key in gold:
                ref=gold[key]
                same(ref["trace_sha256"],sha(f.with_suffix(".trace").read_bytes()),key)
                if opts["semantics"]=="atlas-release" and opts["scopePolicy"]=="final-scope" and not opts["findAny"]:
                    if opts["b"] is None:
                        same([r["status"],r["objective"]],[ref["status"],ref["objective"]],tag)
                    else:
                        expect=ref["prefix_optima_by_reachable_b"]
                        same(r["objective"],expect[str(min(opts["b"],max(map(int,expect))))],tag)
            elif created[key]!="decide":
                same(r["status"],created[key],tag)
            records[tag]=record(r,checked,f,run,out)
            append(out/"verified.jsonl",dict(tag=tag,**records[tag]))
        dump(out/"cross.json",checks)
        summary=rollup(records,d)
        summary.update(fixedPairs=len(fixed["cases"]),graphs=sum(x["graphs"] for x in checks.values()),tasks=len(checks),
                       generated=len(created),seed=550192)
        bad=attacks.attack(out/"mutations",links)
        errors=attacks.failure(out/"failure",inputs["M1"])
        for file in (out/"failure").rglob("*"):
            if file.suffix in (".smt2",".als"): replay(file)
        summary.update(mutations=len(bad),failureTests=len(errors))
        dump(out/"release.json",summary)
        return summary
    finally:
        original.close()
        replay_worker.close()
