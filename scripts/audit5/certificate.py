"""Replay one prefix proof against an external request, without dispatch."""
from pathlib import Path
import json
from . import active
from .source import (read_bytes, truth, verify_graph, gains, Invalid, check, sha,
                     unique, decimal, WS, envelope_fields)
from .model import allocation, validate_model, read, normalize, same, canonical


def external_path(path,run,role):
    path=Path(path)
    check(not path.resolve().is_relative_to(Path(run).resolve()),"external "+role)
    if path.stat().st_nlink>1:
        check(not any(f.is_file() and path.samefile(f) for f in Path(run).rglob("*")),"external "+role)


def lines(path):
    data=path.read_bytes()
    check(data.endswith(b"\n"),"unterminated "+path.name)
    rows=[json.loads(l.decode(),object_pairs_hook=unique,parse_constant=lambda k:check(False,"JSON constant"))
          for l in data[:-1].split(b"\n")]
    check(all(type(z) is dict for z in rows),"invalid journal row")
    return rows


def direct_bytes(request, data):
    """Rebuild the direct-input envelope from trusted bytes, never the run."""
    fields = data.decode("utf8").split("---",5)
    check(len(fields)>=4, "direct header")
    first = next((line for group in fields[:2] for line in
                  group.replace("\r","\n").split("\n") if line.strip(WS)),None)
    check(first is not None,"no samples")
    n = len(first.split("::",1)[0].split(";",1)[0].split(","))
    budget = fields[3].strip(WS)
    bracketed = budget.startswith("[") and budget.endswith("]")
    digits = budget[1:-1] if bracketed else budget
    v = decimal(digits)
    if not bracketed and v>4096: raise OverflowError("depth")
    q = v if bracketed else 2**v-1
    return json.dumps(dict(schema=1,trace=request.name,B=n+q)).encode()


def invocation(timeout):
    check(type(timeout) is int and timeout>0,"external timeout required")
    return dict(protocol=active.VERSION,semantics="atlas-release",engine="macro",fallback=False,
                scopePolicy="final-scope",timeoutMs=timeout,limits=active.limits())


def natural(z):
    return type(z) is int and z>=0


def account(run,r,timeout):
    end=read(run/"end.json")
    same(end,dict(elapsedNs=r["elapsedNs"],resultHash=sha((run/"result.json").read_bytes()),
                  eventsHash=sha((run/"events.jsonl").read_bytes()),closed=True),"terminal seal")
    phases=("compileNs","verifyNs","translateNs","solveNs")
    for name in phases+("elapsedNs","actualCalls","completedCalls"):
        check(natural(r[name]),"negative account")
    check(sum(r[k] for k in phases)<=r["elapsedNs"],"phase overlap")
    complete=r["status"] in ("OPTIMAL","UNSAT")
    check(not complete or r["elapsedNs"]<timeout*10**6,"deadline")
    data=(run/"events.jsonl").read_bytes()
    events=lines(run/"events.jsonl") if data else []
    check(len(events)==2*r["actualCalls"],"pair count")
    completed=compile_ns=translate=solve=0
    last=0
    for i,(a,b) in enumerate(zip(events[::2],events[1::2]),1):
        same([a["call"],b["call"],a["event"]],[i,i,"START"],"call order")
        check(set(a)=={"call","event","atNs","query","model","modelHash","circuit","layout","compileNs"},"start fields")
        check(all(natural(x) for x in (a["atNs"],b["atNs"],a["compileNs"])),"clock fields")
        check(last+a["compileNs"]<=a["atNs"]<=b["atNs"]<=r["elapsedNs"],"clock order")
        last=b["atNs"]
        compile_ns+=a["compileNs"]
        if b["event"]=="FAILURE":
            check(not complete and i==r["actualCalls"],"terminal failure")
            continue
        check(set(b)=={"call","event","atNs","status","translateNs","solveNs","assignment"},"response fields")
        check(b["event"]=="RETURN" and b["status"] in ("SAT","UNSAT"),"decision")
        check(natural(b["translateNs"]) and natural(b["solveNs"]) and
              b["translateNs"]+b["solveNs"]<=b["atNs"]-a["atNs"],"response duration")
        translate+=b["translateNs"]
        solve+=b["solveNs"]
        completed+=1
    same([completed,translate,solve],[r["completedCalls"],r["translateNs"],r["solveNs"]],"accounting")
    check(compile_ns==r["compileNs"] or (not complete and compile_ns<r["compileNs"]),"compile total")
    if not complete:
        check(all(r[key] is None for key in ("objective","directions","gains","witness","certificate","proofLevel","domain"))
              and r["uncovered"] and r["diagnostic"],"incomplete claim")
        raise Invalid("incomplete "+r["status"])
    return events


def verify(request,run,*,timeout_ms,exhaustive=False):
    run,request=Path(run),Path(request)
    external_path(request,run,"request")
    raw=request.read_bytes()
    if request.suffix==".trace":
        data,raw=raw,direct_bytes(request,raw)
    else:
        trace=request.parent/envelope_fields(raw)["trace"]
        external_path(trace,run,"trace")
        data=trace.read_bytes()
    check(raw==(run/"request.json").read_bytes() and data==(run/"input.trace").read_bytes(),"external bytes")
    p=read_bytes(raw,data)
    p["normalized"]=normalize(p)
    command=invocation(timeout_ms)
    same(read(run/"command.json"),command,"invocation")
    r=read(run/"result.json")
    expect=command|{k:p[k] for k in ("sourceHash","requestHash","budget","B","normalized")}
    for k,x in expect.items(): same(r[k],x,k)
    ev=account(run,r,timeout_ms)
    a,bd=allocation(p,p["B"],run)
    f=active.derive(p,a,bd)
    same(read(run/"target.json"),active.wire(f),"source global facts")
    pool=truth(p,p["B"])[0] if exhaustive else None
    cursor=verified=last=0
    first=None
    prev=None
    steps=[]
    best=None
    files={"request.json","input.trace","command.json","bounds.json","target.json","result.json",
           "end.json","events.jsonl"}
    if ev: files.add("worker.log")

    def witness(cand,m,q=None):
        g=cand["witness"]
        val=verify_graph(p,p["B"],g)
        check(val["structural"] and all(val["samples"]) and val["operatorAll"]<=m,"source witness")
        score=gains(val["objective"],val["directions"])
        same(cand["values"],val|dict(gains=score),"concrete scores")
        if q is not None: check(active.accepts((val["binaryReach"],score,None,g),q),"slice")
        return list(score)

    while not f["impossible"]:
        m=active.next_step(f,prev)
        index=len(steps)+1
        folder=f"step-{index}-{m}"
        sd=run/folder
        files.update(folder+"/"+name for name in ("queries.jsonl","goals.json","result.json"))
        pending=iter(lines(sd/"queries.jsonl"))
        levels=None
        before=cursor

        def decide(kind,locks=None,mid=None):
            nonlocal cursor,verified,last,first,levels
            delta=kind=="DELTA"
            pred=dict(kind=kind,m=m,step=index,locks=locks or [],threshold=mid,
                      after=prev["m"] if kind in ("EXTEND","DELTA") else None,
                      incumbent=prev["gains"] if delta else None)
            check(2*cursor<len(ev),"missing decision")
            start,reply=ev[2*cursor:2*cursor+2]
            cursor+=1
            path=f"{folder}/decision-{cursor}.als"
            files.add(path)
            same([start["query"],start["model"]],[pred,path],"next query")
            row=next(pending,None)
            check(row is not None and natural(row["verifyNs"]) and natural(row["checkedNs"]),"check clock")
            check(last+start["compileNs"]<=start["atNs"] and
                  reply["atNs"]+row["verifyNs"]<=row["checkedNs"]<=r["elapsedNs"],"verification order")
            last=row["checkedNs"]
            verified+=row["verifyNs"]
            cand=row["candidate"]
            sat=reply["status"]=="SAT"
            check(sat==(cand is not None),"SAT payload")
            same(row,dict(query=pred,call=cursor,status=reply["status"],candidate=cand,
                          verifyNs=row["verifyNs"],checkedNs=last),"query record")
            if sat:
                if first is None: first=last
                witness(cand,m,pred)
                same(cand,dict(witness=cand["witness"],values=cand["values"],fromCall=cursor),"provenance")
            program=validate_model(p,a,pred,(run/path).read_bytes(),start|reply|row,sd)
            levels=program.levels
            same([lv["priority"] for lv in levels],f["ranks"],"priority list")
            if exhaustive: check(sat==any(active.accepts(x,pred) for x in pool),"decision vs source truth")
            return cand

        seed=decide("FEASIBLE" if prev is None else "EXTEND" if best is None else "DELTA")
        inherited=seed is None and best is not None
        if inherited:
            same(witness(best,m),prev["gains"],"revalidated inheritance")
        if seed is not None:
            best=seed
            prefix=[]
            for i,level in enumerate(levels):
                upper=active.ceiling(f,i,level)
                while True:
                    lower=best["values"]["gains"][i]
                    check(lower<=upper,"rank interval")
                    if lower==upper: break
                    mid=(upper+lower+1)//2
                    hit=decide("LEVEL",prefix[:],mid)
                    if hit is None: upper=mid-1
                    else: best=hit
                prefix.append(lower)
        check(next(pending,None) is None,"unconsumed query")
        vector=best["values"]["gains"] if best else None
        exterior=active.exterior(f,m,vector)
        if exhaustive:
            attainable=[x[1] for x in pool if len(x[3]["nodes"])<=p["n"]+m]
            same(vector,max(attainable,default=None),"prefix optimum")
        saved=read(sd/"result.json")
        duration=saved["inheritNs"]
        check(natural(duration) and (inherited or duration==0),"inheritance time")
        last+=duration
        verified+=duration
        check(last<=r["elapsedNs"],"late inheritance")
        prev=dict(step=index,m=m,after=prev["m"] if prev else None,calls=cursor-before,
                  gains=vector,fromCall=best["fromCall"] if best else None,inherited=inherited,
                  inheritNs=duration,outside=active.wire(exterior))
        same(saved,prev,"step proof")
        steps.append(prev)
        if exterior["reason"]!="OPEN": break
    check(cursor*2==len(ev),"surplus decisions")
    if exhaustive: same(max((x[1] for x in pool),default=None),best["values"]["gains"] if best else None,"global optimum")
    status="OPTIMAL" if best else "UNSAT"
    fields={k:best["values"][k] if best else None for k in ("gains","directions","objective")}
    for k in ("actualCalls","completedCalls","elapsedNs","compileNs","translateNs","solveNs"): expect[k]=r[k]
    expect.update(fields,status=status,diagnostic=None,steps=steps,firstVerifiedNs=first,verifyNs=verified,
                  effectiveScope=a["effective"],domain="COMPLETE@final-scope",uncovered=[],
                  proofLevel="conditional-on-decisions",witness=best["witness"] if best else None,
                  certificate=dict(reason="CONFLICT" if f["impossible"] else prev["outside"]["reason"],
                                   fromCall=best["fromCall"] if best else None))
    same(r,expect,"complete result")
    check(all(not x.is_symlink() for x in run.rglob("*")),"linked evidence")
    same(sorted(x.relative_to(run).as_posix() for x in run.rglob("*") if x.is_file()),sorted(files),"inventory")
    return dict(status=status,calls=cursor,verificationScope="external-invocation",
                proofLevel="source-enumerated" if exhaustive else r["proofLevel"],**fields)
