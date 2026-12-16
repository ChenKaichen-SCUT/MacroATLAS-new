"""Additional L4 model attribution. Invoked only with a trusted, built checkout.

Use the same versioned template library as the emitter, but reconstruct the
request, prefix, incremental context and individual probes independently. No
caller-supplied formula text reaches the template library.
"""
import atexit
from threading import Lock
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"baselines/oracle"))
_work=tempfile.TemporaryDirectory(prefix="L4-recompile-")
dest=Path(_work.name)
worker=None
comparison=None
transport=Lock()


def finish():
    for handle in (worker,comparison):
        if handle is not None and handle.poll() is None:
            handle.stdin.close()
            handle.wait()
            handle.stdout.close()


atexit.register(finish)


@lru_cache(64)
def relocated(request,data):
    row=json.loads(request)
    d=dest/hashlib.sha256(request+b"\x00"+data).hexdigest()
    d.mkdir(exist_ok=True)
    (d/"input.trace").write_bytes(data)
    req=d/"fresh.json"
    req.write_text(json.dumps(dict(row,trace="input.trace")),encoding="utf8")
    return req


@lru_cache(2048)
def alloy(request,data,engine,b,sample):
    with transport:
        return instantiate(request,data,engine,b,sample)


def instantiate(request,data,engine,b,sample):
    global worker
    if worker is None:
        cp=os.pathsep.join(["target/classes","lib/AlloyMax-1.0.3.jar",(ROOT/"target/runtime-classpath.txt").read_text().strip()])
        worker=subprocess.Popen(["java","-cp",cp,"cmu.s3d.ltl.extensions.LegacySchema",str(dest)],
                                cwd=ROOT,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
    worker.stdin.write(f"{relocated(request,data)}\t{engine}\t{b}\t{sample}\n")
    worker.stdin.flush()
    value=worker.stdout.readline().strip()
    if not re.fullmatch("[0-9a-f]{64}",value):
        raise RuntimeError("legacy schema unavailable")
    return value


@lru_cache(80)
def instance(request,data,n,b,session):
    from extension_spec import Spec
    from extension_encoding import Encoding,total
    spec=Spec(relocated(request,data))
    incremental=session=="incremental"
    e=Encoding(spec,spec.hi if incremental else b,n)
    if incremental:
        e.solver.push()
        e.solver.add(total(e.is_binary(i) for i in range(n))<=b)
    return e


def smt(request,data,q,session,text):
    # A single-threaded child owns its context, including retained frames and
    # all AST destruction. A concurrent caller can run its own Z3 solver safely.
    global comparison
    with transport:
        if comparison is None:
            comparison=subprocess.Popen([sys.executable,"-B","-u",str(Path(__file__).resolve()),"check"],
                cwd=ROOT,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,encoding="ascii")
        msg=[request.hex(),data.hex(),q,session,text]
        comparison.stdin.write(json.dumps(msg,ensure_ascii=True)+"\n")
        comparison.stdin.flush()
        result=comparison.stdout.readline().strip()
        if result not in ("yes","no"):
            raise RuntimeError("legacy SMT schema unavailable")
        return result=="yes"


def compare(request,data,q,session,text):
    import z3
    e=instance(request,data,q["size"],q["b"],session)
    solver=e.solver
    solver.push()
    try:
        for j,n in enumerate(q["locks"]):
            solver.add(e.scores[j]==n)
        i,k=q["level"],q["threshold"]
        if i is not None:
            solver.add(e.scores[i]>=k if e.spec.goals[i].maximum else e.scores[i]<=k)
        ref=solver.to_smt2()
        if text==ref: return True
        # The API can renumber lets or reorder declarations after a check.
        # Keep the full list of commands and declaration multiset, then compare
        # every resolved assertion, preserving occurrence counts and order.
        def commands(source):
            level=0
            declarations=[]
            count=0
            for n,c in enumerate(source):
                if c=="(":
                    if level==0: start=n
                    level+=1
                if c==")":
                    level-=1
                    if level==0:
                        expr=source[start:n+1]
                        if re.match(r"\(assert\s",expr):
                            count+=1
                        else:
                            declarations.append(expr)
            if level: raise ValueError("command boundary")
            return sorted(declarations),count
        if commands(text)!=commands(ref): return False
        a=z3.parse_smt2_string(text)
        b=z3.parse_smt2_string(ref)
        return len(a)==len(b) and all(u.eq(v) for u,v in zip(a,b))
    finally:
        solver.pop()


if __name__=="__main__" and sys.argv[1:]==["check"]:
    for line in sys.stdin:
        req,data,q,session,text=json.loads(line)
        decision=compare(bytes.fromhex(req),bytes.fromhex(data),q,session,text)
        print("yes" if decision else "no",flush=True)
