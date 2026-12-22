"""Verify inputs, all actual witnesses and whole decision files, then prove search."""
from . import active
from functools import lru_cache
from pathlib import Path
from copy import deepcopy
import json
from .source import (read_bytes, truth, verify_graph, gains, optimum, Invalid, Outside,
                     check, sha, unique, scope, decimal, WS, envelope_fields, inputs, scan)
from .model import allocation, directory, validate_model, read, normalize, same


@lru_cache(24)
def _pool(raw,data,s,mode,implicit):
    p=read_bytes(raw,data)
    return truth(p,s,mode,implicit)


def all_graphs(raw,data,s,mode,implicit):
    # Public reports and graph consumers must not own any part of the cache.
    return deepcopy(_pool(raw,data,s,mode,implicit))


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


def sequence(p,o,i):
    B=p["B"]
    start=max(3,min(p["q"]//2,6))
    count=max(0,(B-start+1)//2) if o["scopePolicy"]=="first-sat" else 0
    return start+2*i if i<count else B if i==count else None


def schedule(intervals):
    """Minimum enclosing span of ordered rounds containing their calls (I)."""
    if not intervals:
        return 0
    latest=None
    for upper,end,duration in reversed(intervals):
        latest=upper if latest is None else min(upper,latest-duration)
        check(latest+duration>=end,"round overlap")
    finish=latest
    for _,end,duration in intervals:
        finish=max(finish+duration,end)
    return finish-latest


def matches(row,query):
    k,g,_,_=row
    pref=query["locks"]
    if k>query["b"] or tuple(pref)!=g[:len(pref)]: return False
    if query["kind"]=="DELTA": return k>query["after"] and g>tuple(query["incumbent"])
    if query["threshold"] is not None: return g[len(pref)]>=query["threshold"]
    return True


def formula(graph):
    def show(i):
        op,children=graph["nodes"][i]
        name={"And":"&","Or":"|","Imply":"->","Until":"U","Neg":"!"}.get(op,op)
        return name+("("+",".join(map(show,children))+")" if children else "")
    return show(graph["root"])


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


PROTOCOL="release-r6.2"
BASE={"protocol","modelVersion","caseId","options","semantics","scopePolicy","engine","search",
      "backend","representation","fallback","timeoutMs"}
COST={"translateNs","solveNs","verifyNs","compileNs"}
COMMON=BASE|COST|{"status","objective","witness","proofLevel","certificate","actualCalls","completedCalls",
                  "controlCalls","lastRoundCalls","scopes","elapsedNs"}
IDENTITY={"sourceHash","requestHash","budget","B","alphabet","normalization"}
CLAIM={"scopeSequence","effectiveScope","b","domain"}
START={"call","query","model","modelHash","circuit","compileNs","catalogHit","layout","protocol"}
EVENT={"request","engine","event","atNs","call","protocol"}


def fields(row,keys,what):
    check(type(row) is dict and row.keys()==keys,what+" fields")


def natural(v):
    return type(v) is int and v>=0


def invocation(cmd,r,config,timeout_ms):
    progressive=cmd.get("protocol")==active.VERSION
    if progressive:
        check(config is not None and timeout_ms is not None,"external invocation required")
        same(cmd["limits"],active.limits(),"resource settings")
    check(progressive or cmd.get("protocol")==PROTOCOL,"unsupported evidence version, use the pinned historical verifier")
    fields(cmd,BASE|({"limits"} if progressive else set()),"command")
    if progressive: check(cmd.keys()<=r.keys(),"missing invocation fields")
    for key,v in cmd.items(): same(r[key],v,"option "+key)
    o=cmd["options"]
    if progressive:
        check(o.get("engine")=="macro" and o.get("materialization") in ("full","progressive"),"materialization route")
    fields(o,({"materialization"} if progressive else set())|{"semantics","engine","search","scopePolicy","b","firstQuotient","sampleQuotient",
              "reuse","stopRule","smtSession","expected","findAny","stride","blockWidth","timeCircuit"},"configuration")
    if config is not None: same(o,config,"requested options")
    if timeout_ms is not None: same(timeout_ms,cmd["timeoutMs"],"requested timeout")
    check(natural(cmd["timeoutMs"]) and 0<cmd["timeoutMs"]<=2**53,"timeout")
    check(r["fallback"] is False and type(o["findAny"]) is bool and type(o["expected"]) is bool,"operation")
    macro=o["engine"]=="macro"
    check(o["engine"] in ("tiny","macro","atlas-b","smt") and o["search"] in ("adaptive","guided","full","fixed")
          and o["scopePolicy"] in ("first-sat","final-scope") and o["semantics"] in
          ("atlas-release","atlas-paper-cost"),"release route")
    check(natural(o["b"]) if o["search"]=="fixed" else o["b"] is None,"prefix configuration")
    check(natural(o["stride"]) and o["stride"]>0 and o["stopRule"] in ("classic","enhanced")
          and o["reuse"] in ("off","catalog","delta","both"),"stride or reuse")
    check(macro if o["search"]=="guided" else (o["stride"],o["stopRule"],o["reuse"])==(1,"classic","off"),"guided mode")
    check(o["smtSession"] in (("fresh","incremental") if o["engine"]=="smt" else ("fresh",)),"session")
    check(all(o[k] in (("on","off") if macro else ("off",)) for k in ("firstQuotient","sampleQuotient")),"quotient")
    check(o["blockWidth"] in (("narrow","enhanced","1","2","3","4") if macro else ("narrow",)) and
          o["timeCircuit"] in (("classic","profile") if macro else ("classic",)),"encoding options")
    same(cmd["modelVersion"],"macro-profile-v2" if o["timeCircuit"]=="profile" else "classic-v2","model version")
    for k in COST|{"actualCalls","completedCalls","controlCalls","lastRoundCalls","elapsedNs"}:
        check(natural(r[k]),"invalid counter "+k)
    return dict(externalConfigChecked=config is not None,timeoutChecked=timeout_ms is not None,
                verificationScope="internal-only" if config is None else
                "external-options" if timeout_ms is None else "external-invocation")


def inventory(run,allowed):
    expected={run/name for name in allowed}
    files=set()
    folders=set()
    for f in run.rglob("*"):
        check(not f.is_symlink(),"linked evidence")
        (files if f.is_file() else folders).add(f)
    parents={p for f in expected for p in f.parents if run in p.parents}
    check(files==expected and folders==parents,"unattributed or missing artifact")


def incomplete(r,run):
    """No incomplete state can establish either truth value or a bound."""
    fields(r,COMMON|({"limits","attempt"} if r["protocol"]==active.VERSION else set())|{"diagnostic"}|(IDENTITY if "sourceHash" in r else set()),"failed result")
    same([r[k] for k in ("witness","objective","certificate","proofLevel")],[None,None,None,"none"],"failed claim")
    check(isinstance(r["diagnostic"],str) and (run/"failure.txt").is_file(),"failure diagnostic")
    journal=run/"events.jsonl"
    records=lines(journal) if journal.exists() else []
    for i,h in enumerate(records):
        same((h["protocol"],h["call"],h["engine"]),(r["protocol"],1+i//2,r["engine"]),"failed call")
        if i%2==0:
            check(h["event"]=="START","failed start")
            fields(h,EVENT|START,"failed start")
        elif h["event"]=="FAILURE":
            fields(h,EVENT|{"status","diagnostic"},"failure")
            check(i==len(records)-1 and h["status"]==r["status"] and h["diagnostic"]==r["diagnostic"],"failure link")
        else:
            check(h["event"]=="RETURN","failed return")
    check(len(records)==2*r["actualCalls"] and r["completedCalls"]==sum(e["event"]=="RETURN" for e in records),
          "failed accounting")
    raise Invalid("incomplete "+r["status"])


def verify(request,run,exhaustive=False,payload=None,config=None,replay=None,timeout_ms=None):
    request,run=Path(request),Path(run)
    check(not run.is_symlink() and not any(f.is_symlink() for f in run.rglob("*")),"linked evidence")
    r=read(run/"result.json")
    cmd=read(run/"command.json")
    identity=invocation(cmd,r,config,timeout_ms)
    protocol=cmd["protocol"]
    new=protocol==active.VERSION
    extra={"limits"} if new else set()
    same(cmd["caseId"],request.stem,"case")
    o=cmd["options"]
    engine,mode=o["engine"],o["semantics"]
    for k in ("engine","search","scopePolicy","semantics"): same(r[k],o[k],"invocation "+k)
    same(r["backend"],{"tiny":"ordered-enumeration","smt":"Z3"}.get(engine,"AlloyMax-1.0.3/SAT4J"),"backend")
    same(r["representation"],{"tiny":"ordered","smt":"adjacency","macro":"blocks","atlas-b":"explicit"}[engine],"route")
    if r["status"] in ("CAPACITY","TIMEOUT","UNKNOWN","BACKEND_ERROR","INVALID_MODEL"): incomplete(r,run)
    direct=request.suffix==".trace"
    allowed={"command.json","result.json"}
    external_path(request,run,"request")
    external=request.read_bytes()
    raw=None if direct else external
    if not direct:
        check((run/"request.json").read_bytes()==raw,"envelope")
        allowed.add("request.json")
    # Never count an evidence mismatch as a source error, even on invalid input.
    error=None
    original=None
    try:
        if direct: original=external
        else:
            doc=envelope_fields(raw)
            target=request.parent/doc["trace"]
    except (ValueError,TypeError,KeyError) as exc:
        error=exc
    if not direct and error is None:
        # Evidence-identity failures must never count as source rejections.
        external_path(target,run,"trace")
        original=target.read_bytes()
    if payload is not None: check(original==payload,"payload mismatch")
    if original is not None:
        payload=original
        check((run/"input.trace").read_bytes()==payload,"trace")
        allowed.add("input.trace")
        formed=False
        try:
            if direct:
                raw=direct_bytes(request,payload)
                _,expr=inputs(raw,payload)
                scan(payload,expr)
                formed=True
            p=read_bytes(raw,payload)
        except (ValueError,KeyError,TypeError,IndexError) as exc:
            error=exc
        if direct:
            check((run/"request.json").is_file()==formed,"direct envelope presence")
        if formed:
            check((run/"request.json").read_bytes()==raw,"direct envelope mismatch")
            allowed.add("request.json")
    if error is not None:
        same(r["status"],"UNSUPPORTED" if isinstance(error,Outside) else "INVALID_INPUT","reject")
        fields(r,COMMON|extra|{"diagnostic"},"source rejection")
        same([r[k] for k in ("actualCalls","completedCalls","controlCalls","lastRoundCalls",
                              "certificate","objective","witness","proofLevel","scopes")],
             [0,0,0,0,None,None,None,"none",[]],"invalid dispatch")
        check(all(r[k]==0 for k in COST) and type(r["diagnostic"]) is str,"source diagnostic")
        inventory(run,allowed)
        return dict(status=r["status"],calls=0,proofLevel="source-rejection",**identity)
    allowed.update(("source.json","sample.json","request.json"))
    if (run/"alloy.log").exists():
        check(engine in ("macro","atlas-b") and r["actualCalls"]>0,"unexpected worker log")
        allowed.add("alloy.log")
    check((run/"request.json").is_file() and (run/"source.json").is_file(),"missing accepted source")
    same(read(run/"source.json"),p,"independent source, bindings and offsets")
    same(r["proofLevel"],"pending-independent-check","source proof label")
    same(read(run/"sample.json"),normalize(p),"normalization")
    same([r[k] for k in ("sourceHash","requestHash","B","alphabet","budget")],
         [sha(payload),sha(raw),p["B"],p["ops"],p["budget"]],"identity")
    check(r["status"] in ("SAT","OPTIMAL","UNSAT") and r["scopes"],"incomplete outcome")
    same(r["normalization"],"primitive-rotate-1","normalizer")
    def at(i): return sequence(p,o,i)
    implicit=not o["findAny"]
    events=lines(run/"events.jsonl") if (run/"events.jsonl").exists() else []
    if events: allowed.add("events.jsonl")
    check(all(natural(h["atNs"]) for h in events),"invalid clock")
    check([e["atNs"] for e in events]==sorted(e["atNs"] for e in events),"clock")
    call=0
    models=set()
    total={k:0 for k in ("compileNs","verifyNs","translateNs","solveNs")}
    replayed=0
    controls=0
    final=None
    tested=[]
    stats=[]
    deltas=[]
    check(type(r["scopes"]) is list,"scopes array")
    intervals=[]
    prior_verify=0
    for step,stage in enumerate(r["scopes"]):
        check(type(stage["rounds"]) is list,"rounds array")
        fields(stage,{"request","effectiveScope","firstCall","lastCall","status","rounds","certificate","width"},"scope")
        s=at(step)
        check(not final and s is not None,"past first sat")
        sd=run/(active.folder(s,step+1) if new else f"scope-{s}")
        tested.append(s)
        a,bd=allocation(p,s,o,sd)
        same([stage["request"],stage["effectiveScope"],stage["firstCall"]],[s,a["effective"],call+1],"step")
        exhaustive_here=exhaustive or engine=="tiny"
        if exhaustive_here:
            pool,hist=all_graphs(raw,payload,s,mode,implicit)
            stats.append(hist)
        else: pool=None
        plan,book=directory(p,a,o,sd,bool(stage["rounds"])) if engine=="macro" else (None,None)
        same(stage["width"],plan["width"] if plan else None,"scope width")
        allowed.add(sd.name+"/bounds.json")
        if plan:
            allowed.add(sd.name+"/observation-plan.json")
            if stage["rounds"]: allowed.add(sd.name+"/representative-proof.json")
        if stage["rounds"] and engine!="tiny" and not new: allowed.add(sd.name+"/goals.json")
        search=o["search"]
        high=bd["high"] if search=="guided" else bd["ceiling"]
        low=bd["low"] if search=="guided" else 0
        if search=="fixed": low=high=min(bd["ceiling"],o["b"])
        if search=="full": low=high
        stop="STATIC_UNSAT" if search=="guided" and bd["conflict"] else "CONTINUE"
        if new:
            f=active.derive(p,a,bd,o)
            same(read(sd/"target.json"),active.wire(f),"global proof")
            allowed.add(sd.name+"/target.json")
            high=f["target"]
            stop="STATIC_UNSAT" if f["impossible"] else "CONTINUE"
        if stop=="STATIC_UNSAT": check(not stage["rounds"] and not any(z[0]<=high for z in pool or []),"false static exclusion")
        before_scope=call
        last=None
        b=low
        planned=set()
        for ordinal,summary in enumerate(stage["rounds"],1):
            extra_step=set()
            if new:
                m,b=active.next_step(f,o,last)
                rd=sd/f"step-{ordinal}-{m}-{b if b<10**128 else 'large'}"
                extra_step={"m","step","prev","outside","preflight"}
                same([summary["m"],summary["step"],summary["prev"]],[m,ordinal,ordinal-1 or None],"rectangle predecessor")
                allowed.add((rd/"goals.json").relative_to(run).as_posix())
                pre=active.physical(p,a,dict(m=m,b=b,step=ordinal),plan)
                same(summary["preflight"],dict(**pre,m=m,b=b,matrixBytes=8*pre["w"]**2),"physical layout")
            else:
                rd=sd/f"round-{b}"
            check(stop=="CONTINUE" and b<=high and summary["b"]==b,"prefix order")
            fields(summary,COST|extra_step|{"b","request","candidate","locked","method","actualCalls","firstCall",
                                 "lastCall","certificate","optimistic","elapsedNs"},"round")
            check(all(natural(summary[k]) for k in COST|{"elapsedNs","b","firstCall","lastCall","actualCalls"}),"round counters")
            planned.add(rd.name)
            for path in ("result.json","queries.jsonl"): allowed.add((rd/path).relative_to(run).as_posix())
            same(read(rd/"result.json"),summary,"round linkage")
            same((summary["request"],summary["firstCall"]),(s,call+1),"round start")
            queries=lines(rd/"queries.jsonl")
            base=call
            cursor=iter(queries)
            template=None
            def consume(kind,locks=(),threshold=None,after=None,incumbent=None):
                nonlocal call,template,replayed,prior_verify
                q=dict(kind=kind,b=b,locks=list(locks),threshold=threshold,after=after,incumbent=incumbent)
                if new: q.update(m=m,step=ordinal)
                z=next(cursor,None)
                check(z is not None,"missing decision")
                same(z["query"],q,"exact lock, threshold or slice")
                call+=1
                same(z["call"],call,"query serial")
                check(len(events)>=2*call,"incomplete call")
                start,end=events[2*call-2:2*call]
                returned={"status","solveNs","translateNs"}|({"enumerated","feasible"} if engine=="tiny"
                        else {"assignment","frames","session"})
                fields(start,START|EVENT,"start")
                fields(end,returned|EVENT,"return")
                fields(z,START|returned|{"candidate","verifyNs"},"decision")
                same(z["protocol"],protocol,"journal version")
                check(all(natural(z[k]) for k in COST),"negative time")
                for item,tag in ((start,"START"),(end,"RETURN")):
                    same([item[k] for k in ("request","engine","call","event")],[s,engine,call,tag],"journal")
                    for field in set(item)-{"request","atNs","engine","event"}:
                        same(item[field],z[field],"event "+field)
                check({"query","model","modelHash","circuit","compileNs","catalogHit"}<=start.keys() and
                      {"status","solveNs","translateNs"}<=end.keys(),"event fields")
                check(end["atNs"]-start["atNs"]>=z["solveNs"]+z["translateNs"],"backend duration")
                if call>1:
                    check(start["atNs"]-events[2*call-3]["atNs"]>=prior_verify+z["compileNs"],
                          "inter-call duration")
                prior_verify=z["verifyNs"]
                status=z["status"]
                check(status in ("SAT","UNSAT"),"decision status")
                if engine=="tiny":
                    same([z[k] for k in ("model","modelHash","circuit","layout","catalogHit","enumerated","feasible")],
                         [None,None,None,None,False,sum(hist.values()),sum(v[0]<=b for v in pool)],"enumeration")
                else:
                    file=rd/(f"decision-{call}."+("smt2" if engine=="smt" else "als"))
                    models.add(file)
                    allowed.add(file.relative_to(run).as_posix())
                    same(z["model"],file.relative_to(run).as_posix(),"decision path")
                    same(z["catalogHit"],engine=="macro" and o["reuse"] in ("both","catalog") and
                         call>before_scope+1,"cache identity")
                    same((z["session"],z["frames"]),(o["smtSession"],[0,1,0]) if engine=="smt" else
                         ("fresh",[0,0]),"active stack")
                    check("assignment" in end,"missing valuation")
                    template=validate_model(p,a,o,plan,book,q,file.read_bytes(),z,rd if new else sd)
                    if new:
                        for key in ("origin","priority","kind","direction"):
                            same([x[key] for x in template.terms.values()],[x[key] for x in f["terms"]],"source rank "+key)
                    if replay:
                        verdict=replay(file,status)
                        check(verdict is None or verdict is True,"replay disagreement")
                        replayed+=1
                match=active.accepts if new else matches
                if pool is not None:
                    same(status=="SAT",any(match(u,q) for u in pool),"independent query truth")
                candidate=z["candidate"]
                same(candidate is not None,status=="SAT","decode status")
                if candidate is not None:
                    fields(candidate,{"fromCall","values","regions","witness"},"candidate")
                    if engine!="macro": same(candidate["regions"],None,"non-macro regions")
                    same(candidate["fromCall"],call,"witness origin")
                    g=candidate["witness"]
                    values=verify_graph(p,s,g,mode,implicit)
                    if engine=="tiny":
                        check(all(k<i for i,(_,args) in enumerate(g["nodes"]) for k in args),
                              "unordered enumeration witness")
                    v=list(gains(values["objective"],values["directions"]))
                    same(candidate["values"],dict(values,gains=v),"graph and measures")
                    check(values["structural"] and all(values["samples"]) and
                          match((values["binaryReach"],tuple(v),None,g),q),"source witness")
                    if template:
                        # Every grounded contribution must agree with an actual source occurrence.
                        same([z["priority"] for z in template.terms.values()],[u[0] for u in values["components"]],"components")
                return candidate
            locked=[]
            if engine=="tiny":
                winner,how=consume("ENUMERATE"),"ENUMERATE"
            else:
                how="FRESH"
                if last and last["candidate"] and o["reuse"] in ("delta","both"):
                    winner=consume("DELTA",after=[last["m"],last["b"]] if new else last["b"],incumbent=last["candidate"]["values"]["gains"])
                    how="IMPROVE" if winner else "INHERIT"
                    deltas.append(how)
                    if not winner:
                        winner=last["candidate"]
                        if new:
                            point=verify_graph(p,s,winner["witness"],mode,implicit)
                            check(point["operatorAll"]<=m and point["binaryReach"]<=b,"inherited point")
                            same(point|dict(gains=gains(point["objective"],point["directions"])),winner["values"],"inherited scores")
                elif new and last and o["reuse"] in ("delta","both"):
                    check(last["candidate"] is None,"extension requires empty domain")
                    winner=consume("EXTEND",after=[last["m"],last["b"]])
                    how="EXTEND"
                else:
                    winner=consume("FEASIBLE")
                if winner and how!="INHERIT":
                    for j,lev in enumerate(template.levels):
                        lo=winner["values"]["gains"][j]
                        hi=active.ceiling(f,j,lev) if new else lev["hi"]
                        check(lev["lo"]<=lo<=hi,"endpoints")
                        while lo!=hi:
                            check(lo<hi,"inconsistent exclusion")
                            mid=(lo+hi+1)//2
                            hit=consume("LEVEL",locked,mid)
                            if hit:
                                lo=hit["values"]["gains"][j]
                                winner=hit
                            else: hi=mid-1
                        locked.append(lo)
            check(next(cursor,None) is None,"unaccounted query")
            same([summary["method"],summary["candidate"],summary["locked"]],[how,winner,locked],"inheritance and locks")
            if pool is not None:
                same(winner and winner["values"]["objective"],optimum([z for z in pool if not new or len(z[3]["nodes"])<=m+p["n"]],b),"prefix optimum")
            optimistic=None
            if new:
                gain=winner["values"]["gains"] if winner else None
                outside=active.exterior(f,m,b,gain,o["stopRule"]=="enhanced")
                same(summary["outside"],active.wire(outside),"exterior coverage")
                reasons={outside[z]["reason"] for z in "XY"}
                stop="CONTINUE" if "OPEN" in reasons else "BOUND" if "BOUND" in reasons else "EXHAUSTED"
            elif search=="fixed": stop="FIXED"
            elif b==high: stop="EXHAUSTED"
            elif winner and template:
                optimistic=[v["hi"] for v in template.levels]
                if implicit:
                    residual=b+1 if o["stopRule"]=="classic" else b+bd["L"]+bd["U"]
                    optimistic[-1]-=max(residual,int(mode=="atlas-release"))
                if winner["values"]["gains"]>=optimistic: stop="BOUND"
            same((summary["optimistic"],summary["certificate"]),(optimistic,stop),"unseen-domain bound")
            same((summary["lastCall"],summary["actualCalls"]),(call,call-base),"call charge")
            for field in total:
                amount=sum(q[field] for q in queries)
                check(amount==summary[field] and amount>=0,"round costs")
                total[field]+=amount
            span=events[2*call-1]["atNs"]-events[2*base]["atNs"]
            check(summary["elapsedNs"]>=span+queries[0]["compileNs"]+prior_verify,"round time span")
            intervals.append((events[2*base]["atNs"]-queries[0]["compileNs"],
                              events[2*call-1]["atNs"]+prior_verify,summary["elapsedNs"]))
            last=summary
            final=winner
            b=min(high,b+o["stride"])
        check(stop!="CONTINUE" and stage["certificate"]==stop,"truncated scope")
        same(stage["lastCall"],call,"scope end")
        same(stage["status"],"SAT" if final else "UNSAT","step outcome")
        same(sorted(planned),sorted(v.name for v in sd.glob("step-*" if new else "round-*")),"round folders")
        if pool is not None:
            same(final and final["values"]["objective"],optimum(pool,high),"covering optimum")
    check(final or at(len(tested)) is None,"scope coverage")
    lower=schedule(intervals)
    check(lower<r["timeoutMs"]*1_000_000,"decision deadline")
    check(r["elapsedNs"]>=lower and r["elapsedNs"]>=sum(total.values()) and
          all(v["elapsedNs"]>=sum(v[k] for k in total) for z in r["scopes"] for v in z["rounds"]),
          "elapsed time coverage")
    check({f.name for f in run.glob("scope-*")}=={active.folder(s,i+1) if new else f"scope-{s}" for i,s in enumerate(tested)},"scope folders")
    check(models=={f for f in run.rglob("*") if f.suffix in (".als",".smt2")},"unattributed file")
    same((r["scopeSequence"],r["effectiveScope"],r["certificate"],r["b"],r["domain"]),
         (tested,a["effective"],stop,last["b"] if last else None,
          ("PREFIX" if search=="fixed" else "COMPLETE")+"@"+o["scopePolicy"]),"claim extent")
    same((r["actualCalls"],r["completedCalls"],len(events),r["lastRoundCalls"]),
         (call,call,2*call,last["actualCalls"] if last else 0),"accounting")
    for k,n in total.items(): same(r[k],n,"total "+k)
    keys=COMMON|IDENTITY|CLAIM|extra
    if new:
        keys.update(("m","uncovered"))
        same((r["m"],r["uncovered"]),(last["m"] if last else None,[]),"final rectangle")
        check(r["elapsedNs"]<r["timeoutMs"]*1_000_000,"total deadline")
    if final:
        keys.update(final,final["values"],{"formula"})
        if engine=="macro": allowed.add("explicit-regions.json")
        for k,v in (final|final["values"]).items(): same(r[k],v,"attainer "+k)
        same(r["formula"],formula(final["witness"]),"presentation")
        if engine=="macro": same(read(run/"explicit-regions.json"),r["regions"],"interfaces")
        same(r["status"],"OPTIMAL" if r["objective"] else "SAT","label")
    else:
        check(r["status"]=="UNSAT" and r["objective"] is None and r["witness"] is None,"negative outcome")
        attainer_fields={
            "formula","fromCall","regions","values","mask","samples","structural",
            "components","directions","gains","Vall","Vreach","Eall","Ereach",
            "APdeclared","APused","operatorAll","operatorReach","binaryAll","binaryReach"}
        check(attainer_fields.isdisjoint(r) and not (run/"explicit-regions.json").exists(),
              "attainer fields on UNSAT")
    # Only the primary loop compares each query with the source enumeration.
    # The optional expected-text scan below cannot upgrade this verdict.
    primary_enumerated=len(stats)==len(tested)
    journal=run/"enumeration.jsonl"
    if o["expected"]:
        check(journal.is_file(),"missing enumeration journal")
        allowed.add("enumeration.jsonl")
        keys.add("expectation")
        fields(r["expectation"],{"results","status"},"expectation")
        check(type(r["expectation"]["results"]) is list,"expected array")
        transcript=[]
        parts=payload.decode().split("---",5)
        names={x.strip() for x in parts[4].split(";")} if len(parts)>4 else set()
        found=False
        for i,row in enumerate(r["expectation"]["results"]):
            fields(row,{"request","b","visited","gains","match"},"expected result")
            check(not found and at(i) is not None,"expectation scope")
            same(row["request"],at(i),"expectation request")
            pool,hist=all_graphs(raw,payload,at(i),mode,implicit)
            limit=o["b"] if search=="fixed" else scope(p,at(i))[0]
            best=max((v[1] for v in pool if v[0]<=limit),default=None)
            matches_text=[g for k,score,_,g in pool if k<=limit and score==best and formula(g) in names]
            same((row["visited"],row["gains"],row["b"]),(sum(hist.values()),best,limit),"text enumeration")
            transcript.extend([dict(request=at(i),b=limit,event="START",protocol=protocol),dict(row,event="RETURN",protocol=protocol)])
            found=bool(matches_text)
            check(any(json.dumps(row["match"],sort_keys=True)==json.dumps(g,sort_keys=True)
                      for g in matches_text) if found else row["match"] is None,"text match")
            controls+=1
        check(found or at(controls) is None,"incomplete text enumeration")
        same(r["expectation"]["status"],"HIT" if found else "EXHAUSTED","match status")
        same(lines(journal),transcript,"enumeration journal")
    else:
        check("expectation" not in r and not journal.exists(),"unexpected enumeration")
    same(r["controlCalls"],controls,"control calls")
    fields(r,keys,"outcome")
    inventory(run,allowed)
    return dict(status=r["status"],calls=call,models=len(models),replayed=replayed,histograms=stats,
                proofLevel="source-enumerated" if primary_enumerated else "conditional-on-decisions",
                **identity,
                correspondence="complete canonical schema",deltas=deltas,scopeSequence=tested)
