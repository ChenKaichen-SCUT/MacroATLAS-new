#!/usr/bin/env python3
"""One executable snapshot. Only the constrained correctness profile is available."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json,os,re,shutil,subprocess,sys,time
from pathlib import Path
import xml.etree.ElementTree as ET
import z3
from validate_round2 import ROOT,GIT,PY,JAR,save,tree,runtime

FROZEN=["baselines/atlas","datasets","results","artifacts/abc","artifacts/round2",
        "paper-extensions-draft","paper-round2","theory/round2"]
SOURCES=["scripts","method","baselines","lib","pom.xml","requirements.txt","examples",
         "theory","paper-round3",".gitattributes",".gitignore"]


def read(p):
    return json.loads(p.read_bytes())


def require(ok,diagnostic):
    if not ok:raise ValueError(diagnostic)


def snapshot(out,stage,kits):
    files=subprocess.check_output([*GIT,"ls-files","-coz","--exclude-standard","--",*SOURCES],cwd=ROOT)
    sources={n:sha256((ROOT/n).read_bytes()).hexdigest() for n in files.decode().split("\0") if n}
    frozen={name:tree(ROOT/name) for name in FROZEN}
    frozen.update({k:tree(p) for k,p in kits.items()})
    save(out/(stage+"-frozen.json"),frozen)
    save(out/(stage+"-source.json"),sources)
    return sources,frozen


def binaries():
    cp=(ROOT/"target/runtime-classpath.txt").read_text().strip()
    tools={s:Path(shutil.which(s)).resolve() for s in ("java","javac","mvn","python3")}
    return dict(runtime=runtime(),tools={k:dict(file=str(p),sha256=sha256(p.read_bytes()).hexdigest())
                for k,p in tools.items()},jvm=tree(ROOT/"target/classes"),tests=tree(ROOT/"target/test-classes"),
                classpath=cp.split(os.pathsep),front=["target/test-classes","target/classes",str(JAR)])


def execute(v1,r2,kit,out,before):
    kits=dict(v1=v1,r2=r2,kit=kit)
    require(not any(out.is_relative_to(d) for d in (ROOT,*kits.values(),before)),"fresh sibling output required")
    require(__debug__,"assertions must be enabled")
    out.mkdir(parents=True)
    commands=out/"commands"
    commands.mkdir()
    env=os.environ.copy()
    env.update(PYTHONDONTWRITEBYTECODE="1",ROUND2_FAULTS=str(out/"faults"),ROUND2_UNTIL=str(out/"until"),
               BUILD_THEORY="0")
    env.pop("PYTHONOPTIMIZE",None)
    os.environ.setdefault("LIBZ3",str(next((Path(z3.__file__).parent/"lib").glob("libz3.so*"))))
    env["LIBZ3"]=os.environ["LIBZ3"]
    save(out/"environment.json",{k:env.get(k) for k in ("LIBZ3","PDFLATEX","LATEXMK","ROUND2_FAULTS","ROUND2_UNTIL")})

    def step(label,command,cwd=ROOT,extra=None):
        cmd=list(map(str,command))
        log=out/(label+".log")
        start=time.monotonic()
        ctx=dict(argv=cmd,cwd=str(cwd),env=extra or {},log=log.name,exit=None)
        save(commands/(label+".json"),ctx)
        with log.open("wb") as f:
            cp=subprocess.run(cmd,cwd=cwd,stdout=f,stderr=subprocess.STDOUT,env=env|(extra or {}))
        ctx.update(exit=cp.returncode,elapsedMs=int(1000*(time.monotonic()-start)))
        save(commands/(label+".json"),ctx)
        print(label,cp.returncode,ctx["elapsedMs"],flush=True)
        cp.check_returncode()

    def protect(stage):
        for name,folder in [*kits.items(),("abc",ROOT/"artifacts/abc"),("archive",ROOT/"artifacts/round2")]:
            step(name+"-sha-"+stage,["sha256sum","--quiet","-c","SHA256SUMS"],folder)
        step("protected-"+stage,[*GIT,"diff","--exit-code","HEAD","--",*FROZEN])
        step("status-"+stage,[*GIT,"status","--short","-uall"])
        step("whitespace-"+stage,[*GIT,"diff","--check","HEAD"])
        return snapshot(out,stage,kits)

    step("head",[*GIT,"rev-parse","HEAD"])
    start=protect("before")
    step("versions",["sh","-ec","uname -srmo; git --version; mvn --version; java -version; javac -version; "
          "python3 -VV; python3 -B -c 'import z3; print(z3.get_full_version())'; "
          '"${PDFLATEX:-pdflatex}" -version; "${LATEXMK:-latexmk}" -version'])
    step("planning",[*PY,"scripts/run_experiments.py","--output",out/"planning"])
    report=read(out/"planning/plan.json")
    require(report==dict(mode="plan",included=138,rejected=[],dispatched=0),report)
    step("v1-reference",[*PY,v1/"checks/reference.py"])
    step("v1-plan",[*PY,v1/"checks/accept.py","plan"])
    step("selftest",[*PY,r2/"checks/selftest.py"])
    step("reference",[*PY,r2/"checks/plan.py"])
    step("matrix",[*PY,r2/"checks/accept.py","plan"])
    step("sessions",["java","-cp",JAR,r2/"checks/SessionProbe.java"])
    step("interfaces",["javap","-classpath",JAR,"-public",
         "edu.mit.csail.sdg.translator.TranslateAlloyToKodkod","edu.mit.csail.sdg.translator.A4Solution",
         "kodkod.engine.IncrementalSolver","org.sat4j.specs.ISolver","org.sat4j.specs.IProblem"])
    suite=read(ROOT/"scripts/correctness-constrained.json")
    step("build",["sh","scripts/build.sh"],extra={"MAVEN_ARGS":"-Dtest="+",".join(suite["jvm"])})
    actual=[]
    dest=out/"surefire"
    dest.mkdir()
    for f in sorted((ROOT/"target/surefire-reports").glob("TEST-*.xml")):
        root=ET.parse(f).getroot()
        for tc in root.findall("testcase"):
            key=tc.get("classname")+"#"+tc.get("name")
            if key not in suite["jvm"]:continue
            require(all(tc.find(n) is None for n in ("skipped","failure","error")),key)
            actual.append(key)
        shutil.copyfile(f,dest/f.name)
    require(sorted(actual)==suite["jvm"] and f'Tests run: {len(actual)}, Failures: 0, Errors: 0, Skipped: 0'
            in (out/"build.log").read_text(),actual)
    step("python",[*PY,"-m","unittest","-v",*suite["python"]],ROOT/"baselines/oracle")
    lines=(out/"python.log").read_text()
    executed=re.findall(r"(?m)^test_\w+ \((test_\w+\..*?)\) \.\.\. ",lines)
    # Fault injection may print a traceback between the test id and its final ok.
    require(sorted(executed)==suite["python"] and f'Ran {len(executed)} tests' in lines and
            re.search(r"(?m)^OK$",lines) and len(re.findall(r"(?m)(?: \.\.\. |^)ok$",lines))==len(executed),lines)
    save(out/"tested.json",suite)
    deps=binaries()
    save(out/"runtime-before.json",deps)

    def old(name,d,total):
        runner=d/"checks/accept.py"
        step(name+"-run",[*PY,runner,"run","--repo",ROOT,"--out",out/name])
        step(name+"-verify",[*PY,runner,"verify","--out",out/name])
        stats=read(out/name/("kit-summary.json" if name=="v1" else "summary.json"))
        require(stats["passed"]==total and not stats["failures"],stats)
        if name=="r2":
            step("audit",[*PY,"scripts/round2_audit.py",out/name,d/"cases",v1.parent/"joint-01/blackbox"])
            step("study",[*PY,"scripts/round2_study.py",out/name,d/"cases",out/"study"])
        step(name+"-replay",[*PY,r2/"checks/replay.py","--run",out/name,"--jar",JAR,"--out",out/(name+"-replay")])

    def new():
        step("new-run",["bash",kit/"check_new.sh",ROOT,out/"new"])
        for name,count in [("G",42),("P",72),("TZ",256)]:
            require(read(out/"new"/name/"summary.json")["passed"]==count,name)
        step("source-audit",[*PY,"scripts/round3_audit.py",out,kit,before])

    def extra():
        step("native",[*PY,r2/"checks/native.py","--jar",JAR,"--out",out/"native"])
        step("comparison",[*PY,"scripts/round2_native.py","--kit",r2,"--native",out/"native","--out",out/"graphs"])
        step("templates",[*PY,"scripts/round3_graphs.py",out/"templates",kit])
        step("entry",[*PY,"scripts/round2_contracts.py",out/"entry",r2/"cases",out/"faults"])
        step("entry3",[*PY,"scripts/round3_contracts.py",out/"entry3",kit])
        step("random3",[*PY,"scripts/round3_random.py",out/"random3"])
        step("random",[*PY,"scripts/round2_random.py",out/"random"])

    def project():
        step("omitted",[*PY,"scripts/solve_extensions.py","--request",v1/"cases/A04.json",
                        "--engine","macro","--output",out/"omitted"])
        a=read(out/"omitted/result.json")
        require(not a["fallback"] and a["search"]=="adaptive" and a["objective"]==[4] and
                a["status"]=="OPTIMAL" and a["binaryUsed"]==3 and [x["b"] for x in a["rounds"]]==[0,1,2,3],a)
        step("until",[*PY,"scripts/check_until.py"])
        step("project",[*PY,"scripts/check_extensions.py","--seed","21267","--output",out/"project"])

    def latex():
        step("paper-old",[*PY,"theory/round2/prepare_draft.py","--check"])
        step("paper-source",[*PY,"theory/prepare_draft.py","--check"])
        step("theory",["sh","scripts/build_theory.sh"])
        pdf=out/"pdf"
        pdf.mkdir()
        stage=pdf/"manuscript"
        stage.mkdir()
        for n in ("acmart.cls","acmart.bib","main.tex","manuscript-extension.tex"):
            shutil.copyfile(ROOT/"paper-round3"/n,stage/n)
        step("manuscript",[env.get("LATEXMK","latexmk"),"-g","-xelatex","-interaction=nonstopmode",
                           "-halt-on-error","main.tex"],stage)
        for base,name in [(ROOT/"target/theory","extensions"),(stage,"main")]:
            log=(base/(name+".log")).read_text(errors="replace")
            require(not re.search(r"Overfull|undefined references|undefined citations|multiply defined|^! |"
                    r"LaTeX Warning: (?:Reference|Citation).*undefined|Missing character:",log,re.M),name)
            for ext in (".log",".aux",".pdf"):
                shutil.copyfile(base/(name+ext),pdf/(name+ext))
        step("paper-after",[*PY,"theory/prepare_draft.py","--check"])

    with ThreadPoolExecutor(max_workers=6) as pool:
        futures=[pool.submit(old,"v1",v1,241),pool.submit(old,"r2",r2,327)]
        futures.extend(pool.submit(job) for job in (new,extra,project,latex))
        for f in futures:f.result()
    aux=["faults","entry","entry3","random","random3","omitted","until","project","study"]
    step("aux-replay",[*PY,"scripts/round3_replay.py",out/"aux-replay",kit,*[out/d for d in aux]])
    final=protect("after")
    save(out/"runtime-after.json",binaries())
    require(start==final and deps==binaries(),"source or runtime drift")
    digest=sha256((out/"after-source.json").read_bytes()).hexdigest()
    save(out/"joint.json",dict(sourceSHA256=digest,v1=241,r2=327,G=42,P=72,T=224,Z=32,profile=suite["profile"],
         formal=0,plain=0,benchmark=0,logs={p.stem:read(p) for p in commands.glob("*.json")}))
    print("Joint checks passed",digest,flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("v1","r2","kit","output"):
        parser.add_argument("--"+name,required=True,type=Path)
    parser.add_argument("--profile",required=True,choices=["correctness-constrained"])
    parser.add_argument("--before",type=Path,help="directory containing the original before-* evidence")
    a=parser.parse_args()
    execute(a.v1.resolve(),a.r2.resolve(),a.kit.resolve(),a.output.resolve(),
            (a.before or a.output.parent/"baseline").resolve(strict=True))
