#!/usr/bin/env python3
"""One unchanged source snapshot, two original external matrices and the R2 cross-checks."""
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
import z3

ROOT=Path(__file__).resolve().parents[1]
GIT=["git","-c","core.filemode=false"]
PY=["python3","-B"]
JAR=ROOT/"lib/AlloyMax-1.0.3.jar"
FROZEN=["baselines/atlas","datasets","results","artifacts/abc","paper-extensions-draft"]
SOURCES=["scripts","method","baselines","lib","pom.xml","requirements.txt","examples","theory",
         "paper-round2",".gitattributes",".gitignore"]


def save(path,data):
    path.write_text(json.dumps(data,indent=2,sort_keys=True)+"\n")


def tree(folder):
    return {str(p.relative_to(folder)):sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob("*")) if p.is_file()}


def snapshot(out,stage,kit,v1):
    files=subprocess.check_output([*GIT,"ls-files","-coz","--exclude-standard","--",*SOURCES],cwd=ROOT)
    sources={name:sha256((ROOT/name).read_bytes()).hexdigest() for name in files.decode().split("\0")
             if name and name!="paper-round2/main.pdf"}
    frozen={key:tree(ROOT/key) for key in FROZEN}
    frozen.update(kit=tree(kit),previous=tree(v1))
    save(out/(stage+"-frozen.json"),frozen)
    save(out/(stage+"-source.json"),sources)
    return sources,frozen


def runtime():
    jars=(ROOT/"target/runtime-classpath.txt").read_text().strip().split(os.pathsep)
    return {str(f):sha256(f.read_bytes()).hexdigest() for f in [*map(Path,jars),JAR,
            Path(z3.__file__),Path(os.environ["LIBZ3"])]}


def execute(kit,v1,out):
    if out.is_relative_to(ROOT) or out.is_relative_to(kit) or out.is_relative_to(v1):
        raise ValueError("use a new sibling directory for joint verification")
    out.mkdir(parents=True)
    commands=out/"commands"
    commands.mkdir()
    env=os.environ
    env.update(PYTHONDONTWRITEBYTECODE="1",ROUND2_FAULTS=str(out/"faults"),ROUND2_UNTIL=str(out/"until"))
    env.setdefault("LIBZ3",str(next((Path(z3.__file__).parent/"lib").glob("libz3.so*"))))
    save(out/"environment.json",{k:env.get(k) for k in ("LIBZ3","PDFLATEX","LATEXMK","ROUND2_FAULTS","ROUND2_UNTIL")})

    def step(label,command,cwd=ROOT):
        cmd=list(map(str,command))
        log=out/(label+".log")
        start=time.monotonic()
        ctx=dict(argv=cmd,cwd=str(cwd),log=log.name,exit=None)
        save(commands/(label+".json"),ctx)
        with log.open("wb") as f:
            cp=subprocess.run(cmd,cwd=cwd,stdout=f,stderr=subprocess.STDOUT)
        ctx.update(exit=cp.returncode,elapsedMs=int(1000*(time.monotonic()-start)))
        save(commands/(label+".json"),ctx)
        print(label,cp.returncode,ctx["elapsedMs"],flush=True)
        cp.check_returncode()

    def protect(stage):
        for name,folder in [("kit",kit),("v1",v1),("abc",ROOT/"artifacts/abc")]:
            step(name+"-sha-"+stage,["sha256sum","-c","SHA256SUMS"],folder)
        step("protected-"+stage,[*GIT,"diff","--exit-code","HEAD","--",*FROZEN])
        step("status-"+stage,[*GIT,"status","--short","-uall"])
        step("whitespace-"+stage,[*GIT,"diff","--check","HEAD"])
        return snapshot(out,stage,kit,v1)

    step("head",[*GIT,"rev-parse","HEAD"])
    start=protect("before")
    step("selftest",[*PY,kit/"checks/selftest.py"])
    step("reference",[*PY,kit/"checks/plan.py"])
    step("matrix",[*PY,kit/"checks/accept.py","plan"])
    step("native",[*PY,kit/"checks/native.py","--jar",JAR,"--out",out/"native"])
    step("sessions",["java","-cp",JAR,kit/"checks/SessionProbe.java"])
    step("interfaces",["javap","-classpath",JAR,"-public",
         "edu.mit.csail.sdg.translator.TranslateAlloyToKodkod","edu.mit.csail.sdg.translator.A4Solution",
         "kodkod.engine.IncrementalSolver","org.sat4j.specs.ISolver","org.sat4j.specs.IProblem"])
    step("paper-source",[*PY,"theory/round2/prepare_draft.py","--check"])

    def latex():
        step("theory",["sh","scripts/build_theory.sh","round2"])
        stage=out/"manuscript"
        shutil.copytree(ROOT/"paper-round2",stage)
        step("manuscript",[env.get("LATEXMK","latexmk"),"-g","-xelatex","-interaction=nonstopmode",
                            "-halt-on-error","main.tex"],stage)
        docs=out/"pdf"
        docs.mkdir()
        for base,name in [(ROOT/"target/round2-theory","extensions"),(stage,"main")]:
            text=(base/(name+".log")).read_text(errors="replace")
            if re.search(r"Overfull|undefined references|undefined citations|multiply defined|^! |LaTeX Warning: (?:Reference|Citation).*undefined|Missing character:",text,re.M):
                raise ValueError("see "+name+".log")
            for ext in (".log",".aux",".pdf",".blg",".bbl"):
                f=base/(name+ext)
                if f.is_file():
                    shutil.copyfile(f,docs/f.name)
        step("paper-source-after",[*PY,"theory/round2/prepare_draft.py","--check"])

    def second():
        step("r2-run",[*PY,kit/"checks/accept.py","run","--repo",ROOT,"--out",out/"r2"])
        step("r2-verify",[*PY,kit/"checks/accept.py","verify","--out",out/"r2"])
        step("audit",[*PY,"scripts/round2_audit.py",out/"r2",kit/"cases",v1.parent/"joint-01/blackbox"])
        step("replay",[*PY,kit/"checks/replay.py","--run",out/"r2","--jar",JAR,"--out",out/"r2-replay"])

    def extra():
        step("entry",[*PY,"scripts/round2_contracts.py",out/"entry",kit/"cases",out/"faults"])
        step("comparison",[*PY,"scripts/round2_native.py","--kit",kit,"--native",out/"native","--out",out/"graphs"])
        step("random",[*PY,"scripts/round2_random.py",out/"random"])

    # The external runners are unchanged. Wait for the previous runner's real
    # build before launching any other JVM. Never compile two snapshots at once.
    with ThreadPoolExecutor(max_workers=3) as pool:
        first=pool.submit(step,"v1",[*PY,"scripts/validate_extensions.py","--kit",v1,"--output",out/"v1"])
        while not (out/"v1/help.json").exists():
            if first.done():
                first.result()
                raise RuntimeError("missing build evidence")
            time.sleep(2)
        dependencies=runtime()
        save(out/"runtime-before.json",dependencies)
        second_task=pool.submit(second)
        extra_task=pool.submit(extra)
        latex()
        first.result()
        extra_task.result()
        second_task.result()
    step("study",[*PY,"scripts/round2_study.py",out/"r2",kit/"cases",out/"study"])
    final=protect("after")
    save(out/"runtime-after.json",runtime())
    if final!=start or dependencies!=runtime():
        raise RuntimeError("snapshot changed")
    for filename,total in [("v1/blackbox/kit-summary.json",241),("r2/summary.json",327)]:
        stats=json.loads((out/filename).read_bytes())
        if stats["passed"]!=total or stats["failures"]:
            raise RuntimeError(filename)
    digest=sha256((out/"after-source.json").read_bytes()).hexdigest()
    save(out/"joint.json",dict(sourceSHA256=digest,v1=241,r2=327,logs={p.stem:json.loads(p.read_bytes())
         for p in commands.glob("*.json")}))
    print("Joint checks passed",digest,flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("kit","v1","output"):
        parser.add_argument("--"+name,required=True,type=Path)
    args=parser.parse_args()
    execute(args.kit.resolve(),args.v1.resolve(),args.output.resolve())
