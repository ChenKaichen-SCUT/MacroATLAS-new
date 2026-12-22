"""Only process-level controls and deliberately damaged copies. Never used by search."""
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch
import json
import shutil
import sys
import time
from hashlib import sha256

from release import search,backends,encoding
from audit5 import certificate,source
from live import test


def write(path,x):
    path.write_bytes((json.dumps(x)+"\n").encode())


def read(path):
    return json.loads(path.read_bytes())


def corrupt(folder,task,operation,tag):
    dest=folder/"damaged"/tag
    shutil.copytree(folder/"genuine",dest)
    files={k:dest/(k+".json") for k in ("result","target","bounds","request","end")}
    events=dest/"events.jsonl"
    rows=[json.loads(z) for z in events.read_bytes().splitlines()]
    data={k:read(p) for k,p in files.items()}
    operation(data,rows,dest)
    for k,p in files.items():
        if read(p)!=data[k]: write(p,data[k])
    events.write_bytes(b"".join((json.dumps(z)+"\n").encode() for z in rows))
    seal=data["end"]
    seal.update(resultHash=sha256(files["result"].read_bytes()).hexdigest(),
                eventsHash=sha256(events.read_bytes()).hexdigest())
    write(files["end"],seal)
    try: certificate.verify(task,dest,timeout_ms=30000)
    except (source.Invalid,FileNotFoundError) as exc:
        assert (str(exc)=="external bytes")==(tag=="request")
        print("rejected",tag,str(exc))
    else: raise AssertionError(tag)


def mutations(out):
    task=out/"complex.trace"
    task.write_text("""1::0---0::0---G,U---[3]------one sig A extends G {}
one sig B extends A {}
fact { B.l = x0 (root = x0 or root in Until)
       (root in Until implies (root.l=A and root.r=B)) }
soft[2] fact { root in Until }
soft[0] fact { root in Until }
fact { maxsome[1] (G + Until) }
""")
    r=test(task,out/"genuine")
    assert len(r["steps"])==3
    def hidden(d,rows,dest):
        start=next(x for x in rows if x["event"]=="START" and x["header"][0]=="BEGIN" and x["header"][4]==2)
        path=dest/start["payload"]
        # The named G occupies one slot. Forbid a binary at the only other possible Until root.
        actual=path.read_bytes()
        from release import frontend,domain
        p=frontend.load(task)[2]
        c=encoding.construct(p,domain.allocate(p),3).c
        l,r=c.inputs["label/2/Until"],c.inputs["root/2"]
        path.write_bytes(actual+f"-{l} -{r} 0\n".encode())
        assert actual!=path.read_bytes()
        start["header"][12]=sha256(path.read_bytes()).hexdigest()
    def change(k):
        def replace(d,rows,dest):
            for file in sorted(dest.glob("step-*/queries.jsonl")):
                q=certificate.lines(file)
                for item in q:
                    if item["query"][k] is not None:
                        item["query"][k]+=1
                        file.write_bytes(b"".join((json.dumps(z)+"\n").encode() for z in q))
                        return
            raise AssertionError(k)
        return replace
    def exterior(d,rows,dest):
        row=d["result"]["steps"][0]
        row["outside"]["edge"]+=1
        write(dest/f"step-1-{row['m']}"/"result.json",row)
    def reward(d,rows,dest):
        term=next(z for z in d["target"]["terms"] if z["kind"]=="soft" and z["priority"]==0)
        term["upper"]+=1
    for tag,fn in [
        ("request",lambda d,e,x:d["request"].update(trace="other")),
        ("budget",lambda d,e,x:d["result"].update(B=1)),
        ("same-rank-reward",reward),
        ("alias",lambda d,e,x:d["bounds"]["allocation"]["aliases"].update(B="B")),
        ("bitwidth",lambda d,e,x:d["bounds"]["allocation"].update(bitwidth=8)),
        ("hidden-binary-cut",hidden),("predecessor",change("after")),("threshold",change("threshold")),
        ("exterior-floor",exterior),("witness",lambda d,e,x:d["result"]["witness"].update(root=0)),
        ("elapsed",lambda d,e,x:d["result"].update(elapsedNs=d["result"]["elapsedNs"]+1)),
        ("terminal",lambda d,e,x:d["end"].update(closed=False)),
        ("missing",lambda d,e,x:(x/e[0]["payload"]).unlink()),
        ("downgrade",lambda d,e,x:d["result"].update(protocol="release-r6.2")),
        ("account",lambda d,e,x:d["result"].update(translateNs=0)),
        ("uncovered",lambda d,e,x:d["result"].update(uncovered=["open"])),
        ("clock",lambda d,e,x:e[1].update(atNs=0)),
        ("new-axis",lambda d,e,x:e[0].update(b=1)),
        ("extra-frame",lambda d,e,x:e.append(e[-1])),
        ("provenance",lambda d,e,x:d["result"]["certificate"].update(fromCall=0))]:
        corrupt(out,task,fn,tag)


@contextmanager
def expire(stage):
    elapsed=False
    native=time.monotonic_ns
    def clock(): return native()+(100_000_000_000 if elapsed else 0)
    owner,name={"initial":(search.Run,"decide"),"returned":(backends.Worker,"execute"),
                "inherit":(search.Run,"inherit"),"cleanup":(backends.Worker,"close")}[stage]
    method=getattr(owner,name)
    def phase(*a,**kw):
        nonlocal elapsed
        elapsed=stage in ("initial","inherit")
        result=method(*a,**kw)
        if stage!="returned" or a[1][0]=="ASK": elapsed=True
        return result
    with patch.object(search,"monotonic_ns",clock),patch.object(owner,name,phase):
        yield


def failures(out):
    case=out/"inherit.trace"
    case.write_text("1---0---F,G---[3]------fact { root = x0 one (F+G) maxsome[2] (F+G) }")
    r=test(case,out/"inherit")
    assert [z["inherited"] for z in r["steps"]]==[False,True,True]

    def failure(tag,ctx,want):
        d=out/("failure-"+tag)
        with ctx: r=search.solve(case,d,30000)
        assert r["status"]==want and all(r[k] is None for k in
            ("domain","certificate","objective","gains","directions","witness","proofLevel")),(tag,r)
        try: certificate.verify(case,d,timeout_ms=30000)
        except source.Invalid as err: assert str(err)=="incomplete "+want,err
        else: raise AssertionError(tag)
        print(tag,want,r["completedCalls"],r["actualCalls"],r["verifyNs"])
        return r
    for tag in ("initial","returned","inherit","cleanup"):
        z=failure(tag,expire(tag),"TIMEOUT")
        if tag=="initial":assert not z["actualCalls"]
        else: assert z["completedCalls"]>0
    failure("unknown",patch.object(backends.Worker,"execute",return_value=dict(status="UNKNOWN",workNs=0,index=0,assignment=[])),"UNKNOWN")
    failure("capacity",patch.object(encoding.Circuit,"poll",side_effect=MemoryError),"CAPACITY")
    failure("decode",patch.object(search,"recover",side_effect=ValueError("bad root")),"CHECK_FAILED")
    for i,line in enumerate(["","1 SAT 0 1","1 SAT 0 1 2 2\n","1 UNSAT 0 1 2\n","2 UNSAT 0 1\n","1 SAT 1 0 #\n"]):
        failure("bad"+str(i),patch.object(backends.Worker,"execute",
            side_effect=lambda *a:backends.frame(line,"1")),"BACKEND_ERROR")
    native=backends.subprocess.Popen
    for tag,tail in [("extra","print('leftover')"),("exit","sys.exit(7)"),("partial","print('1 UNSAT 1',end='')")]:
        program="import sys\nfor i,x in enumerate(sys.stdin,1):\n print(i,'UNSAT 0 0',flush=True)\n"+tail+"\n"
        def worker(args,**kw):return native([sys.executable,"-c",program],**kw)
        failure(tag,patch.object(backends.subprocess,"Popen",worker),"BACKEND_ERROR")


def extra(out):
    for tag,code in [
        ("static","one sig A extends F {} one sig B,C extends A {} fact {root=A}"),
        ("optional","fact { root in G }"),("unary","fact { root in F }"),
        ("literal","fact { root = x0 }")]:
        trace=out/(tag+".trace")
        trace.write_text("1---0---"+{"literal":"prop","unary":"F"}.get(tag,"F,G")+"---[2]------"+code)
        task=trace
        if tag=="optional":
            task=trace.with_suffix(".json")
            write(task,dict(schema=1,B=3,trace=trace.name,optional=dict(A="G"),
                 objectives=[dict(kind="retain-ports",items=[["A","C","x0"]]),dict(kind="min-size")]))
        z=test(task,out/tag)
        if tag=="static":assert z["actualCalls"]==0 and z["certificate"]["reason"]=="CONFLICT"
    trace=out/"sentinel.trace"
    trace.write_text("1---0---F,U---[4096]------fact { root in F }")
    r=test(trace,out/"sentinel",False)
    assert r["B"]==4097 and r["objective"]==[1] and len(r["steps"])==1
    first=json.loads((out/"sentinel/events.jsonl").read_bytes().splitlines()[0])
    first=read(out/"sentinel/step-1-1/manifest.json")
    assert first["layout"]["w"]==2 and first["layout"]["matrixBytes"]==32
    print("4097 sentinel",first["layout"])
    from release.rectangles import layout
    for m in (1100,4096):
        try:layout(dict(n=1,ops=["Until"]),dict(effective=4097),1,m)
        except MemoryError:pass
        else: raise AssertionError(m)


if __name__=="__main__":
    root=Path(sys.argv[1])
    root.mkdir()
    mutations(root)
    failures(root)
    extra(root)
