#!/usr/bin/env python3
"""Run project validation and the supplied *external* v1 checker into a fresh evidence tree."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import shlex
import subprocess
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
GIT = ["git","-c","core.filemode=false"]
FROZEN = ["datasets","baselines/atlas","results"]
SOURCES = ["method","baselines","lib","pom.xml","scripts","examples","theory"]


def dump(path, data):
    path.write_text(json.dumps(data,indent=2,ensure_ascii=False)+"\n",encoding="utf8")


def snapshot():
    paths = subprocess.check_output([*GIT,"ls-files","-coz","--exclude-standard","--",*SOURCES],cwd=ROOT)
    files = {s:sha256((ROOT/s).read_bytes()).hexdigest() for s in sorted(paths.decode().split("\0")) if s}
    digest = sha256(json.dumps(files,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    return dict(sha256=digest,files=files)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--kit",required=True,type=Path,help="unpacked and trusted extension kit")
    ap.add_argument("--output",required=True,type=Path,help="a new directory, preferably outside the checkout")
    args = ap.parse_args()
    kit, run = args.kit.resolve(), args.output.resolve()
    if not (kit/"checks/accept.py").is_file():
        ap.error("missing external checker")
    if any(path in (run,*run.parents) for path in [kit,*(ROOT/f for f in FROZEN+SOURCES)]):
        ap.error("choose a fresh evidence directory away from source or frozen files")
    run.mkdir(parents=True)
    env = dict(os.environ,PYTHONDONTWRITEBYTECODE="1",BUILD_THEORY="1")
    def step(name, command, cwd=ROOT):
        cmd = [str(x) for x in command]
        start = monotonic()
        print(f"{name}  {shlex.join(cmd)}",flush=True)
        with (run/(name+".log")).open("wb") as log:
            proc = subprocess.run(cmd,cwd=cwd,env=env,stdout=log,stderr=subprocess.STDOUT)
        dump(run/(name+".json"),dict(command=cmd,cwd=str(cwd),log=name+".log",exit=proc.returncode,
                                     seconds=round(monotonic()-start,3)))
        proc.check_returncode()

    def frozen(tag):
        step("kit-"+tag,["sha256sum","-c","SHA256SUMS"],kit)
        step("frozen-"+tag,[*GIT,"diff","--exit-code","HEAD","--",*FROZEN])
        step("untracked-"+tag,[*GIT,"ls-files","--others","--exclude-standard","--",*FROZEN])
        if (run/f"untracked-{tag}.log").stat().st_size:
            raise RuntimeError("new files inside frozen directories")

    def external():
        for action,extra in [("run",["--repo",ROOT]),("verify",[])]:
            step(action,["python3","-B",kit/"checks/accept.py",action,*extra,"--out",run/"blackbox"])

    step("head",[*GIT,"rev-parse","HEAD"])
    step("status",[*GIT,"status","--short","-uall"])
    step("whitespace",[*GIT,"diff","--check","HEAD"])
    step("versions",["sh","-ec",r"""
        uname -srmo
        cat /etc/os-release
        java -version
        mvn -version
        python3 --version
        python3 -c 'import z3;print("Z3",z3.get_version_string())'
        grep -A1 'kotlin-maven-plugin' pom.xml
        sha256sum lib/AlloyMax-1.0.3.jar lib/open-wbo
        "${PDFLATEX:-pdflatex}" --version
    """])
    dump(run/"environment.json",dict(BUILD_THEORY=env["BUILD_THEORY"],PDFLATEX=env.get("PDFLATEX","pdflatex"),
                                     PYTHONDONTWRITEBYTECODE="1"))
    before = snapshot()
    dump(run/"source-before.json",before)
    frozen("before")
    step("reference",["python3","-B",kit/"checks/reference.py"])
    step("plan",["python3","-B",kit/"checks/accept.py","plan"])
    step("build",["sh","scripts/build.sh"])
    step("help",["python3","scripts/solve_extensions.py","--help"])
    with ThreadPoolExecutor(max_workers=1) as pool:
        blackbox = pool.submit(external)
        step("python",["python3","-m","unittest","discover","-s","baselines/oracle","-p","test_*.py","-v"])
        step("until",["python3","scripts/check_until.py"])
        step("project",["python3","scripts/check_extensions.py","--seed","21267","--output",run/"project"])
        # Separate calls exercise the actual supplied A04 input without either selector.
        step("omitted",["python3","scripts/solve_extensions.py","--request",kit/"cases/A04.json",
                        "--engine","macro","--output",run/"omitted"])
        a04 = json.loads((run/"omitted/result.json").read_bytes())
        if (a04["fallback"] or a04["search"]!="adaptive" or a04["status"]!="OPTIMAL"
                or a04["objective"]!=[4] or a04["binaryUsed"]!=3 or [x["b"] for x in a04["rounds"]]!=[0,1,2,3]):
            raise RuntimeError("default A04 failed")
        blackbox.result()
    frozen("after")
    after = snapshot()
    dump(run/"source-after.json",after)
    if before!=after:
        raise RuntimeError("source changed during validation")
    print("Validated",after["sha256"],flush=True)


if __name__=="__main__":
    main()
