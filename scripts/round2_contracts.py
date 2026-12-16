"""Check native entry points, conflicting switches, failure journals and real deadline exits."""
import json
from pathlib import Path
import os
import subprocess
import sys
from round2_audit import ROOT, load, lines, need, metrics, check, Spec


def main(out,cases,faults):
    out.mkdir()
    cp=os.pathsep.join(["target/classes","target/test-classes","lib/AlloyMax-1.0.3.jar",
                       (ROOT/"target/runtime-classpath.txt").read_text().strip()])
    def execute(tag,cmd,file="result.json"):
        with (out/(tag+".log")).open("w") as log:
            print(json.dumps(list(map(str,cmd))),file=log,flush=True)
            proc=subprocess.run(cmd,cwd=ROOT,stdout=log,stderr=log,timeout=120)
            print("exit",proc.returncode,file=log)
        need(proc.returncode==0,tag)
        return load(out/tag/file)
    for tag,opts in enumerate((["--engine","tiny","--search","guided"],
                               ["--engine","smt","--reuse","delta"],["--smt-session","fresh"],
                               ["--search","guided","--b","1"],["--stop-rule","classic"],
                               ["--engine","atlas-b","--search","guided"])):
        name=f"reject-{tag}"
        r=execute(name,[sys.executable,"-B","scripts/solve_extensions.py","--request",cases/"K02.json",
                        "--output",out/name,*opts])
        need(r["status"]=="INVALID_INPUT" and r["diagnostic"] and not r["rounds"] and r["solverCalls"]==0,tag)
    for case in ("B01","K02"):
        for kind in ("cli","experiment","tiny-main"):
            tag=case+"-"+kind
            cmd=["java","-Djava.library.path=./lib","-cp",cp]
            path=cases/(case+".trace")
            if kind=="cli":
                cmd+=["cmu.s3d.ltl.app.CLIKt","--_run",path,"--macro","force","--macro-debug",out/tag]
            elif kind=="experiment":
                cmd+=["cmu.s3d.ltl.experiment.ExperimentMain","--mode","macro","--file",path,"--output",out/tag]
            else:
                cmd+=["cmu.s3d.ltl.macro.search.Rq1TinyMain","--mode","macro","--request",cases/(case+".json"),
                      "--output",out/tag]
            cmd+=["--search","guided","--reuse","catalog","--stop-rule","classic","--sample-quotient","off"]
            r=execute(tag,cmd,"engine.json" if kind=="tiny-main" else "result.json")
            need(r["sampleQuotient"]=="off" and r["stopRule"]=="classic" and r["reuse"]=="catalog",tag)
            need(r["status"]==("UNSAT" if case=="B01" else "OPTIMAL"),tag)
            metrics(out/tag,dict(r,engine="macro"))
    failures={}
    for folder in sorted(faults.glob("jvm-*")):
        r=load(folder/"result.json")
        rows=[q for log in folder.glob("round-*/queries.jsonl") for q in lines(log)]
        need(r["solverCalls"]==len(rows) and r["certificate"] is None and not r["verified"],folder)
        failures[folder.name]=[r["status"],len(rows)]
    need(len(failures)==5,failures)
    print(json.dumps(dict(frontendConflicts=6,nativeEntrypoints=6,faults=failures)))


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
