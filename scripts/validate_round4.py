#!/usr/bin/env python3
"""Joint constrained verification on one source, class, tool and input snapshot."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
import xml.etree.ElementTree as ET
import z3
import validate_round3 as legacy
from validate_round3 import PY,ROOT,GIT,JAR,snapshot,read,save,require,binaries

PROFILE="correctness-constrained"


def execute(v1,r2,r3,kit,before,baseline,out):
    kits=dict(v1=v1,r2=r2,r3=r3,r4=kit)
    require(not any(out.is_relative_to(p) for p in (ROOT,*kits.values(),before,baseline)),"sibling output")
    out.mkdir(parents=True)
    commands=out/"commands"
    commands.mkdir()
    os.environ.setdefault("LIBZ3",str(next((Path(z3.__file__).parent/"lib").glob("libz3.so*"))))
    env={**os.environ,"PYTHONDONTWRITEBYTECODE":"1"}
    env.pop("PYTHONOPTIMIZE",None)
    require(__debug__,"enable assertions")
    require(not subprocess.check_output([*GIT,"status","--porcelain","-uall"],cwd=ROOT),"commit snapshot first")
    head=subprocess.check_output([*GIT,"rev-parse","HEAD"],cwd=ROOT).decode().strip()
    suite=read(ROOT/"scripts/correctness-constrained-round4.json")
    require(suite["legacySHA256"]==sha256((ROOT/"scripts/correctness-constrained.json").read_bytes()).hexdigest(),"legacy suite")
    save(out/"profile.json",dict(head=head,tests=suite))
    legacy.SOURCES.extend(["spec/round4","proof-map.md","paper-round4"])
    legacy.FROZEN.extend(["paper-round3","artifacts/round3"])
    def step(label,argv,cwd=ROOT,**extra):
        context=dict(argv=list(map(str,argv)),cwd=str(cwd),env=extra,exit=None)
        log=out/(label+".log")
        save(commands/(label+".json"),context)
        with log.open("wb") as output:
            cp=subprocess.run(context["argv"],cwd=cwd,env=env|extra,stdout=output,stderr=subprocess.STDOUT)
        context["exit"]=cp.returncode
        save(commands/(label+".json"),context)
        print(label,cp.returncode,flush=True)
        cp.check_returncode()

    def freeze(name):
        for label,src in kits.items():
            step(label+"-hash-"+name,["sha256sum","--quiet","-c","SHA256SUMS"],src)
        step("protected-"+name,[*GIT,"diff","--exit-code","HEAD","--",*legacy.FROZEN])
        step("map-"+name,[*PY,"scripts/round4_map.py",kit])
        data=snapshot(out,name,kits)
        require(subprocess.check_output([*GIT,"rev-parse","HEAD"],cwd=ROOT).decode().strip()==head,"head drift")
        return data
    start=freeze("before")
    def existing():
        step("legacy",[*PY,"scripts/validate_round3.py","--v1",v1,"--r2",r2,"--kit",r3,"--before",before,
                       "--profile",PROFILE,"--output",out/"legacy"])
    def papers():
        stage=out/"pdf"
        stage.mkdir()
        for label,name,folder in [("proof","extensions","theory/round4"),("paper","main","paper-round4")]:
            dst=stage/label
            dst.mkdir()
            for file in (ROOT/folder).iterdir():
                if file.suffix in (".tex",".bib",".cls"):
                    shutil.copyfile(file,dst/file.name)
            if label=="proof":
                for passno in (1,2):
                    step("proof"+str(passno),[env.get("PDFLATEX","pdflatex"),"-halt-on-error",
                         "-interaction=nonstopmode",name+".tex"],dst)
            else:
                step("paper",[env.get("LATEXMK","latexmk"),"-g","-xelatex","-interaction=nonstopmode",
                              "-halt-on-error",name+".tex"],dst)
            log=(dst/(name+".log")).read_text(errors="replace")
            require((dst/(name+".pdf")).is_file() and not re.search(
                r"Overfull|undefined references|undefined citations|multiply defined|^! |"
                r"LaTeX Warning: (?:Reference|Citation).*undefined|Missing character:",log,re.M),label)
    def extra():
        step("jvm",["mvn","-P"+PROFILE,"-B","-ntp","-s","scripts/maven-settings.xml",
                   "-Dtest="+",".join(suite["jvm"]),"surefire:test"],ROUND4_FAULTS=str(out/"faults"))
        report=next((ROOT/"target/surefire-reports").glob("TEST-*.RoundFourTest.xml"))
        shutil.copyfile(report,out/report.name)
        cases=ET.parse(report).getroot().findall("testcase")
        actual=sorted(c.get("classname")+"#"+c.get("name") for c in cases
                      if all(c.find(x) is None for x in ("skipped","error","failure")))
        require(actual==suite["jvm"] and len(actual)==len(cases)==4,actual)
        step("python",[*PY,"-m","unittest","-v",*suite["python"]],ROOT/"scripts")
        actual=sorted(re.findall(r"(?m)^test_\w+ \((test_round4\..*?)\) \.\.\. ok$",(out/"python.log").read_text()))
        require(actual==suite["python"],actual)
        step("fault-replay",[*PY,"scripts/round3_replay.py",out/"fault-replay",kit,out/"faults"])
    def fourth():
        step("new",["bash",kit/"check_new.sh",ROOT,out/"r4"],JOBS="3")
        step("verify",[*PY,kit/"matrix.py","verify","--out",out/"r4/run"])
        s=read(out/"r4/run/summary.json")
        require(s["calls"]==s["passed"]==385 and s["complete"],s)
    def study():
        step("study",[*PY,"scripts/round4_study.py",out/"study",kit,r3,"3"])
        step("study-replay",[*PY,kit/"checks/replay.py","--run",out/"study/run","--jar",JAR,"--out",out/"study-replay"])
    with ThreadPoolExecutor(5) as pool:
        old=pool.submit(existing)
        pdf=pool.submit(papers)
        while not (out/"legacy/runtime-before.json").is_file():
            if old.done():
                old.result()
                raise ValueError("missing build fingerprint")
            time.sleep(1)
        deps=binaries()
        save(out/"runtime-before.json",deps)
        futures=[pool.submit(f) for f in (extra,fourth,study)]
        failures=[]
        for f in [old,pdf,*futures]:
            try:
                f.result()
            except Exception as error:
                failures.append(str(error))
        require(not failures,failures)
    # Detached programs have neither module search paths nor solver imports.
    isolated=out/"isolated"
    isolated.mkdir()
    for name in ("verify_source_certificate.py","round4_audit.py","round4_attacks.py"):
        shutil.copyfile(ROOT/"scripts"/name,isolated/name)
    step("certificates",["python3","-I","-B","round4_audit.py",out,out/"certificates",before,v1,r2,r3,kit,baseline],isolated)
    step("attacks",[*PY,"round4_attacks.py",out/"attacks",out/"study/run",out/"r4/run",out/"legacy/new"],isolated)
    require(len(read(out/"attacks/attacks.json"))>=56,"missing mutations")
    frozen=freeze("after")
    end=binaries()
    save(out/"runtime-after.json",end)
    require(start==frozen and deps==end and read(out/"legacy/runtime-before.json")==deps,"changed snapshot")
    plan=read(out/"legacy/planning/plan.json")
    require(plan["dispatched"]==0 and plan["included"]==138,"planning only")
    for record in read((out/"certificates/records.json")).keys():
        cmd=out/record/"command.json"
        if cmd.exists():
            require(not any("/datasets/" in item for item in read(cmd)),"dataset source")
    summary=dict(head=head,sourceSHA256=sha256((out/"before-source.json").read_bytes()).hexdigest(),
                 formal=0,plain=0,datasetDispatch=plan["dispatched"],profile=PROFILE,
                 configurationChecks=suite["external"],audit=read(out/"certificates/summary.json"),
                 mutations=len(read(out/"attacks/attacks.json")),generated=read(out/"study/generation.json"),
                 replay={name:read(out/name/"summary.json") for name in ("r4/replay","study-replay","fault-replay")},
                 commands={f.stem:read(f)["exit"] for f in commands.glob("*.json")})
    save(out/"joint.json",summary)
    print("Joint checks passed",head,summary["sourceSHA256"],flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    for key in ("v1","r2","r3","kit","before","output"):
        ap.add_argument("--"+key,type=Path,required=True)
    ap.add_argument("--baseline",type=Path,help="S0 R4 matrix output, default OUTPUT/../before")
    ap.add_argument("--profile",choices=[PROFILE],required=True)
    a=ap.parse_args()
    execute(*(v.resolve() for v in (a.v1,a.r2,a.r3,a.kit,a.before,a.baseline or a.output.parent/"before",a.output)))
