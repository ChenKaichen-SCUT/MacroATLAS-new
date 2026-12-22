"""One historical registration. No automatic dataset discovery or retry mode.
The registry root is fixed relative to the frozen checkout, outside its tree.
"""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import signal
import subprocess as sp
import sys
import time

M=Path(__file__).resolve().parents[2]
A=M.parent/"atlas"
O=M.parent/"registered"
D=M.parent/"observer"
PIN="e0cd7f88b309126421103d858617a0042138e39c"
PLAN=M/"spec/single/study/plan.json"
WALL=30_000_000_000


def need(v):
    if not v: raise RuntimeError("registration invariant")


def save(p,record):
    with p.open("x") as f:
        json.dump(record,f,indent=2)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
    fd=os.open(p.parent,os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def clean():
    return not sp.check_output(["git","-C",A,"status","--porcelain"])


def alive(group):
    try: os.killpg(group,0)
    except ProcessLookupError: return False
    return True


def reap():
    while True:
        try:
            if os.waitpid(-1,os.WNOHANG)[0]==0: break
        except ChildProcessError: break


def timed(command,folder):
    with (folder/"stdout.txt").open("xb") as out,(folder/"stderr.txt").open("xb") as err:
        start=time.monotonic_ns()
        proc=sp.Popen(command,stdout=out,stderr=err,stdin=sp.DEVNULL,cwd=folder,start_new_session=True)
        while True:
            if proc.poll() is not None:
                reap()
                if not alive(proc.pid): break
            if time.monotonic_ns()-start>=WALL: break
            time.sleep(.002)
        stop=time.monotonic_ns()
        timeout=stop-start>=WALL
        if timeout and alive(proc.pid):
            try: os.killpg(proc.pid,signal.SIGKILL)
            except ProcessLookupError: pass
        proc.wait()
        reap()
        while alive(proc.pid):
            time.sleep(.005)
            reap()
        end=time.monotonic_ns()
    return dict(wallNs=stop-start,cleanupNs=end-stop,startMonoNs=start,endMonoNs=stop,
                deadlineNs=WALL,externalTimeout=timeout,exit=proc.returncode,processGroup=proc.pid,
                memory="NA",reportedOOM=b"OutOfMemory" in (folder/"stderr.txt").read_bytes())


def arguments(col,file,dest,cp):
    if col=="M":
        return ["python3","-B",str(M/"scripts/solve_extensions.py"),"--request",str(file),
                "--timeout-ms","30000","--output",str(dest/"run")]
    java=["java","-Xms512m","-Xmx3g",f"-Djava.library.path={A}/lib","-cp"]
    if col=="A":
        return java+[cp,"cmu.s3d.ltl.app.CLIKt","-f",str(file),"-s","SAT4JMax","-T","30"]
    need(col=="S")
    return java+[str(D)+":"+cp,"FinalScopeKt",str(file)]


def run():
    need(not O.exists() and not sys.flags.optimize)
    need(platform.system()=="Linux" and ctypes.CDLL(None).prctl(36,1,0,0,0)==0)
    cp=(D/"atlas.cp").read_text().strip()
    need(sp.check_output(["git","-C",A,"rev-parse","HEAD"]).decode().strip()==PIN and clean())
    plan=json.loads(PLAN.read_bytes())
    need(sha(PLAN)=="6834e3a5ee2b5abc1518b616f7f004f569a093b3438d2facd27bc0a13037d155")
    need([i["id"] for i in plan]==[k+str(i) for i in range(1,5) for k in "CU"])
    files={}
    for idx,item in enumerate(plan):
        need(item["order"]==("MAS","ASM","SMA")[idx%3])
        paths=[root/item["path"] for root in (M/"datasets/original",A/"benchmark")]
        for p in paths:
            need(sha(p)==item["sha256"])
            b=p.read_bytes()
            need(hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==item["blob"])
        files[item["id"]]=paths
    gate=M.parent/"candidate.json"
    record=json.loads(gate.read_bytes())
    need(record["commit"]==(M/"revision").read_text().strip())
    for path,value in record["sha256"].items(): need(sha(M/path)==value)
    need((M.parent/"candidate-result/validation/done.txt").is_file())
    libs=[*(Path(z) for z in (cp+":"+(D/"compiler.cp").read_text().strip()+":"+
               (M/"target/runtime-classpath.txt").read_text().strip()).split(":") if z.endswith(".jar")),
          M/"lib/AlloyMax-1.0.3.jar"]
    classes=[p for root in (A/"target/classes",M/"target/classes",D) for p in root.rglob("*.class")]
    O.mkdir()
    save(O/"freeze.json",dict(plan=plan,candidate=record,atlas=PIN,cleanBefore=clean(),
          jars={str(x):sha(x) for x in libs},classes={str(x):sha(x) for x in classes},
          system=platform.uname(),python=sys.version,javaToolOptions=os.getenv("JAVA_TOOL_OPTIONS"),
          resources="WSL allocation, no tree RSS sampler. New session per process with subreaper.",
          java=sp.check_output(["java","-version"],stderr=sp.STDOUT).decode()))
    for row in plan:
        for col in row["order"]:
            key=row["id"]
            dest=O/key/col
            dest.mkdir(parents=True)
            source=files[key][int(col!="M")]
            need(sha(source)==row["sha256"])
            args=arguments(col,source,dest,cp)
            save(dest/"dispatch.json",dict(id=key,column=col,command=args,source=sha(source),
                    candidate=record["commit"],cwd=str(dest),registeredNs=time.time_ns()))
            result=timed(args,dest)
            save(dest/"measurement.json",result)
            print(key,col,result,flush=True)
    save(O/"finish.json",dict(cleanAfter=clean(),cells=24))
    need(clean())


if __name__=="__main__": run()
