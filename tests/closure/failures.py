"""In-memory controls. Never launch a process. Reuse saved replies by event identity."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from contextlib import ExitStack
import json,sys
from release import search,backends,frontend,domain,encoding,rectangles,active_bounds
from audit5 import certificate,source
from independent import raw,read,rows

HIDDEN=("objective","gains","directions","witness","certificate","proofLevel","proofNs","domain")

def simulation(out,path,name,tag,request=None):
    original=out/"runs"/name
    events=rows(original/"events.jsonl")
    req=request or out/"requests"/(name+".trace")
    hit=[]
    tick=100
    def inject(op):
        hit.append(op)
    def close(*args,**kwargs):
        if tag=="cleanup":
            inject(tag)
            raise backends.MissingDecision("BACKEND_ERROR","cleanup failed")
    def worker(self,h,body,deadline,sent):
        nonlocal tick
        op=h[0]
        a,b=events[2*(h[5]-1):2*h[5]]
        assert op==a["header"][0] and h[3:8]==a["header"][3:8] and h[8:13]==a["header"][8:13]
        if tag=="load" and op=="BEGIN":
            inject(tag)
            raise backends.MissingDecision("BACKEND_ERROR","load aborted")
        if tag=="badAppend" and op=="APPEND":
            inject(tag)
            b.update(status="LOAD_CONFLICT",index=1)
        if tag=="incumbentConflict" and op=="BEGIN" and h[3]>1:
            inject(tag)
            b.update(status="LOAD_CONFLICT",index=h[11])
        sent()
        if tag=="noConclusion" and op=="BEGIN":
            inject(op)
            b.update(status="UNKNOWN",index=0)
        if op=="ASK" and b["status"]=="SAT" and not hit and tag not in ("cleanup","incumbentConflict","badAppend","inherit"):
            inject(tag)
            ids=b["assignment"]
            corrupt={"half":"1 SAT 0","wrongFrame":"2 SAT 1 0 2\n","trailing":"1 SAT 0 0 2\n1 SAT 0 0 2\n",
                     "payload":"1 UNSAT 0 0 2\n","empty":""}
            if tag in corrupt:return backends.frame(corrupt[tag],"1")
            if tag in ("unknown","timeout"):b.update(status=tag.upper(),assignment=[])
            if tag=="missing":ids.pop()
            if tag=="extra":ids.append(h[10]+1)
            if tag=="same":ids[1]=ids[0]
            if tag=="opposite":ids[1]=-ids[0]
            if tag=="permuted":ids.reverse()
            if tag=="bool":ids[0]=True
            if tag=="zero":ids[0]=0
            if tag=="aux":ids[0]=next(i for i in range(2,h[10]+1) if i not in set(map(abs,ids)))
            if tag=="wrongSign":ids[:]=[-abs(i) for i in ids]
        b["workNs"]=0
        return b

    def simulate():
        nonlocal tick
        with ExitStack() as group:
            for key,fn in [("launch",lambda *_:None),("execute",worker),("close",close)]:
                group.enter_context(patch.object(backends.Worker,key,fn))
            group.enter_context(patch.object(backends.subprocess,"Popen",side_effect=AssertionError("real process")))
            if tag=="capacity":
                def stop(*args):
                    inject(tag)
                    raise MemoryError("simulated")
                group.enter_context(patch.object(encoding.Circuit,"poll",stop))
            if tag=="decode":
                group.enter_context(patch.object(search,"recover",side_effect=ValueError("wrong graph")))
            if tag=="inherit":
                def fail(*args):
                    inject(tag)
                    raise ValueError("inheritance")
                group.enter_context(patch.object(search.Run,"inherit",fail))
            if tag=="expired":
                group.enter_context(patch.object(search,"monotonic_ns",lambda:tick))
                original_append=search.append
                def append(file,x):
                    nonlocal tick
                    original_append(file,x)
                    if x.get("event")=="START":
                        inject(tag)
                        tick+=30000*10**6
                group.enter_context(patch.object(search,"append",append))
            return search.solve(req,path,30000)
    result=simulate()
    if request:
        assert result["status"]=="OPTIMAL",result
        return result
    assert hit,(tag,"unreached")
    expect="BACKEND_ERROR" if tag in ("load","cleanup","half","wrongFrame","trailing","payload","empty") else {
          "timeout":"TIMEOUT","unknown":"UNKNOWN","capacity":"CAPACITY","noConclusion":"UNKNOWN","expired":"TIMEOUT"}.get(tag,"CHECK_FAILED")
    assert result["status"]==expect and all(result[k] is None for k in HIDDEN),(tag,result)
    counts=[result[k] for k in search.CALLS]
    assert counts==sorted(counts,reverse=True)
    if tag in ("missing","extra","same","opposite","permuted","bool","zero","aux","timeout","unknown"):
        assert counts==[1,1,0,0]
    if tag in ("wrongSign","decode"):assert counts==[1,1,1,0]
    if tag in ("expired","load","noConclusion","capacity"):assert not result["steps"] and not any(counts)
    try:certificate.verify(req,path,timeout_ms=30000)
    except source.Invalid as err:assert str(err)=="incomplete "+expect,err
    else:raise AssertionError("false certificate")
    return dict(injected=tag,detected=result["diagnostic"],stage=result["failedStage"],status=expect,counts=counts)

def deadline(tmp,delta):
    request=tmp/"conflict.trace"
    request.write_text("1---0---F---[1]------fact { root in F no F }")
    folder=tmp/f"edge{delta}"
    tick=0
    def clock():return tick
    def close(*_args,**_kwargs):
        nonlocal tick
        tick=30000*10**6+delta
    with patch.object(search,"monotonic_ns",clock),patch.object(backends.Worker,"close",close),patch.object(
            backends.Worker,"launch",side_effect=AssertionError("unexpected launch")):
        r=search.solve(request,folder,30000)
    assert r["elapsedNs"]==tick and not r["actualCalls"] and not r["steps"]
    if delta<0:
        assert r["status"]=="UNSAT" and r["proofNs"]==tick
        certificate.verify(request,folder,timeout_ms=30000,exhaustive=True)
    else:
        assert r["status"]=="TIMEOUT" and all(r[k] is None for k in HIDDEN)
    return [delta,r["status"],tick]

def metamorphic(out,tmp):
    name="locks"
    def semantic(req):
        p=frontend.load(req)[2]
        a=domain.allocate(p)
        b=domain.bound(p,a)
        f=active_bounds.derive(p,a,b)
        for k in ("sourceHash","requestHash","spans"):p.pop(k)
        for x in b["facts"]:x.pop("sourceSpan")
        for x in b["rewrites"]:x.pop(4)
        return p,a,b,f,rectangles.layout(p,a,1,f["M"])
    def queries(run):
        return [[(r["query"],r["action"],r["assumptions"],r["region"],r["status"]) for r in rows(p)]
                for p in sorted(run.glob("step-*/queries.jsonl"))]
    req=out/"requests"/"locks.trace"
    original=out/"runs"/"locks"
    before=semantic(req)
    old_open=Path.open
    denied={"artifacts","results","expectations.json","datasets","reference"}
    def restricted(path,*args,**kwargs):
        assert not denied.intersection(path.parts),path
        return old_open(path,*args,**kwargs)
    with patch.object(Path,"open",restricted):
        for j,fake in enumerate(["UNSAT","OPTIMAL 999"]):
            folder=tmp/f"elsewhere{j}"
            folder.mkdir()
            f=folder/f"name{j}.trace"
            text=req.read_text().replace("------","---"+fake+"--- /* other */\n").replace("{","{  ").replace("}","} // ignored\n")
            f.write_text(text)
            assert before==semantic(f)
            result=simulation(out,folder/"memory",name,"alpha",f)
            assert result["sourceHash"]!=read(original/"result.json")["sourceHash"]
            assert queries(original)==queries(folder/"memory")
            assert [p.read_bytes() for p in sorted(original.glob("step-*/*.cnf"))]==[p.read_bytes() for p in sorted((folder/"memory").glob("step-*/*.cnf"))]
            try:certificate.verify(f,original,timeout_ms=30000)
            except source.Invalid as ex:assert str(ex)=="external bytes"
            else:raise AssertionError("request not bound")
    return 2

def main(out,dest):
    with TemporaryDirectory() as td:
        tmp=Path(td)
        faults=[]
        import io,time
        from unittest.mock import Mock
        for code,tail in [(7,b""),(0,b"unexpected frame")]:
            w=backends.Worker(tmp/"unused")
            w.worker=Mock(stdin=io.BytesIO(),stdout=io.BytesIO(tail))
            w.worker.wait.return_value=code
            try:w.close(time.monotonic_ns()+5_000_000_000)
            except backends.MissingDecision as ex:
                assert ex.status=="BACKEND_ERROR"
                faults.append(dict(injected="exit" if code else "surplus",detected=str(ex),status=ex.status,stage="cleanup"))
            else:raise AssertionError("worker termination accepted")
        for tag in ("half wrongFrame trailing payload empty load cleanup badAppend incumbentConflict "
                    "noConclusion missing extra same opposite permuted bool zero aux wrongSign unknown timeout "
                    "capacity decode inherit expired").split():
            name="D07" if tag in ("inherit","incumbentConflict") else "D01" if tag=="noConclusion" else "locks"
            faults.append(simulation(out,tmp/tag,name,tag))
        result=dict(faults=faults,deadline=[deadline(tmp,x) for x in (-1,0,1)],metadata=metamorphic(out,tmp))
    dest.write_bytes(raw(result))
    print("failure controls",len(faults),result["deadline"],"renamed",result["metadata"])

if __name__=="__main__":main(*map(Path,sys.argv[1:]))
