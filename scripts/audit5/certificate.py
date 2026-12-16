"""Verify inputs, all actual witnesses and whole decision files, then prove search."""
from functools import lru_cache
from pathlib import Path
import json
from .source import (read_bytes, truth, verify_graph, gains, optimum, Invalid, Outside,
                     check, sha, unique, scope)
from .model import allocation, directory, validate_model, read, normalize, same


@lru_cache(24)
def all_graphs(raw,data,s,mode,implicit):
    p=read_bytes(raw,data)
    return truth(p,s,mode,implicit)


def lines(path):
    return [json.loads(l,object_pairs_hook=unique) for l in path.read_bytes().splitlines()]


def sequence(p,o):
    if o["scopePolicy"]=="final-scope": return [p["B"]]
    check(o["scopePolicy"]=="first-sat","policy")
    s=max(3,min(p["q"]//2,6))
    return [*range(s,p["B"],2),p["B"]]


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


def verify(request,run,exhaustive=False,payload=None,config=None,replay=None):
    r=read(run/"result.json")
    cmd=read(run/"command.json")
    same(cmd["caseId"],request.stem,"case")
    for k,value in cmd.items(): same(r[k],value,"option "+k)
    o=cmd["options"]
    if config is not None: same(o,config,"requested options")
    mode=o["semantics"]
    engine=o["engine"]
    check(mode in ("atlas-release","atlas-paper-cost") and not r["fallback"],"mode")
    check((o["search"]=="fixed")== (o["b"] is not None) and o["stride"]>=1,"prefix configuration")
    check(engine=="macro" or o["search"]!="guided" and o["firstQuotient"]==o["sampleQuotient"]=="off","engine config")
    same([o[k] for k in ("engine","search","scopePolicy","semantics")],
         [r[k] for k in ("engine","search","scopePolicy","semantics")],"invocation")
    same(r["backend"],{"tiny":"ordered-enumeration","smt":"Z3"}.get(engine,"AlloyMax-1.0.3/SAT4J"),"backend")
    same(r["representation"],{"tiny":"ordered","smt":"adjacency","macro":"blocks","atlas-b":"explicit"}[engine],"route")
    if request.suffix==".trace":
        raw=(run/"request.json").read_bytes()
        payload=request.read_bytes()
    else:
        raw=request.read_bytes()
        same((run/"request.json").read_bytes().hex(),raw.hex(),"envelope")
    try:
        if payload is None: payload=(request.parent/read(request)["trace"]).read_bytes()
        check((run/"input.trace").read_bytes()==payload,"trace")
        p=read_bytes(raw,payload)
    except (ValueError,KeyError,TypeError,IndexError) as err:
        if isinstance(err,Invalid) and str(err)=="trace":
            raise
        same(r["status"],"UNSUPPORTED" if isinstance(err,Outside) else "INVALID_INPUT","reject")
        check(not r["actualCalls"] and r["certificate"] is None and r["witness"] is None
              and not list(run.glob("scope-*")) and not (run/"events.jsonl").exists(),"invalid dispatch")
        return dict(status=r["status"],calls=0,proofLevel="source-rejection")
    same(read(run/"source.json"),p,"independent source, bindings and offsets")
    same(read(run/"sample.json"),normalize(p),"normalization")
    same([r[k] for k in ("sourceHash","requestHash","B","alphabet","budget")],
         [sha(payload),sha(raw),p["B"],p["ops"],p["budget"]],"identity")
    check(r["status"] in ("SAT","OPTIMAL","UNSAT") and r["scopes"],"incomplete outcome")
    seq=sequence(p,o)
    implicit=not o["findAny"]
    events=lines(run/"events.jsonl") if (run/"events.jsonl").exists() else []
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
    for step,stage in enumerate(r["scopes"]):
        check(not final and step<len(seq),"past first sat")
        s=seq[step]
        sd=run/f"scope-{s}"
        tested.append(s)
        a,bd=allocation(p,s,o,sd)
        same([stage["request"],stage["effectiveScope"],stage["firstCall"]],[s,a["effective"],call+1],"step")
        exhaustive_here=exhaustive or engine=="tiny"
        if exhaustive_here:
            pool,hist=all_graphs(raw,payload,s,mode,implicit)
            stats.append(hist)
        else: pool=None
        plan,book=directory(p,a,o,sd,bool(stage["rounds"])) if engine=="macro" else (None,None)
        search=o["search"]
        high=bd["high"] if search=="guided" else bd["ceiling"]
        low=bd["low"] if search=="guided" else 0
        if search=="fixed": low=high=min(bd["ceiling"],o["b"])
        if search=="full": low=high
        stop="STATIC_UNSAT" if search=="guided" and bd["conflict"] else "CONTINUE"
        if stop=="STATIC_UNSAT": check(not stage["rounds"] and not pool,"false static exclusion")
        before_scope=call
        last=None
        b=low
        planned=set()
        for summary in stage["rounds"]:
            check(stop=="CONTINUE" and b<=high and summary["b"]==b,"prefix order")
            rd=sd/f"round-{b}"
            planned.add(rd.name)
            same(read(rd/"result.json"),summary,"round linkage")
            same((summary["request"],summary["firstCall"]),(s,call+1),"round start")
            queries=lines(rd/"queries.jsonl")
            base=call
            cursor=iter(queries)
            template=None
            def consume(kind,locks=(),threshold=None,after=None,incumbent=None):
                nonlocal call,template,replayed
                q=dict(kind=kind,b=b,locks=list(locks),threshold=threshold,after=after,incumbent=incumbent)
                z=next(cursor,None)
                check(z is not None,"missing decision")
                same(z["query"],q,"exact lock, threshold or slice")
                call+=1
                same(z["call"],call,"query serial")
                start,end=events[2*call-2:2*call]
                for item,tag in ((start,"START"),(end,"RETURN")):
                    same([item[k] for k in ("request","engine","call","event")],[s,engine,call,tag],"journal")
                    for field in set(item)-{"request","atNs","engine","event"}:
                        same(item[field],z[field],"event "+field)
                check({"query","model","modelHash","circuit","compileNs","catalogHit"}<=start.keys() and
                      {"status","solveNs","translateNs"}<=end.keys(),"event fields")
                status=z["status"]
                check(status in ("SAT","UNSAT"),"decision status")
                if engine=="tiny":
                    check(not z["model"] and z["enumerated"]==sum(hist.values()) and
                          z["feasible"]==sum(v[0]<=b for v in pool),"enumeration")
                else:
                    file=rd/(f"decision-{call}."+("smt2" if engine=="smt" else "als"))
                    models.add(file)
                    same(z["model"],file.relative_to(run).as_posix(),"decision path")
                    same(z["catalogHit"],engine=="macro" and o["reuse"] in ("both","catalog") and
                         call>before_scope+1,"cache identity")
                    same((z["session"],z["frames"]),(o["smtSession"],[0,1,0]) if engine=="smt" else
                         ("fresh",[0,0]),"active stack")
                    check("assignment" in end,"missing valuation")
                    template=validate_model(p,a,o,plan,book,q,file.read_bytes(),z,sd)
                    if replay:
                        replay(file,status)
                        replayed+=1
                if pool is not None:
                    same(status=="SAT",any(matches(u,q) for u in pool),"independent query truth")
                candidate=z["candidate"]
                same(candidate is not None,status=="SAT","decode status")
                if candidate:
                    check(candidate["fromCall"]==call,"witness origin")
                    g=candidate["witness"]
                    values=verify_graph(p,s,g,mode,implicit)
                    v=list(gains(values["objective"],values["directions"]))
                    same(candidate["values"],dict(values,gains=v),"graph and measures")
                    check(values["structural"] and all(values["samples"]) and
                          matches((values["binaryReach"],tuple(v),None,None),q),"source witness")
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
                    winner=consume("DELTA",after=last["b"],incumbent=last["candidate"]["values"]["gains"])
                    how="IMPROVE" if winner else "INHERIT"
                    deltas.append(how)
                    if not winner: winner=last["candidate"]
                else:
                    winner=consume("FEASIBLE")
                if winner and how!="INHERIT":
                    for j,lev in enumerate(template.levels):
                        lo=winner["values"]["gains"][j]
                        hi=lev["hi"]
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
                same(winner and winner["values"]["objective"],optimum(pool,b),"prefix optimum")
            optimistic=None
            if search=="fixed": stop="FIXED"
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
            last=summary
            final=winner
            b=min(high,b+o["stride"])
        check(stop!="CONTINUE" and stage["certificate"]==stop and stage["lastCall"]==call,"truncated scope")
        same(stage["status"],"SAT" if final else "UNSAT","step outcome")
        same(sorted(planned),sorted(v.name for v in sd.glob("round-*")),"round folders")
        if pool is not None:
            same(final and final["values"]["objective"],optimum(pool,high),"covering optimum")
    check(final or tested==seq,"scope coverage")
    check(r["elapsedNs"]>=sum(total.values()) and
          all(v["elapsedNs"]>=sum(v[k] for k in total) for z in r["scopes"] for v in z["rounds"]),
          "elapsed time coverage")
    check({f.name for f in run.glob("scope-*")}=={f"scope-{s}" for s in tested},"scope folders")
    check(models=={f for f in run.rglob("*") if f.suffix in (".als",".smt2")},"unattributed file")
    same((r["scopeSequence"],r["effectiveScope"],r["certificate"],r["b"],r["domain"]),
         (tested,a["effective"],stop,last["b"] if last else None,
          ("PREFIX" if search=="fixed" else "COMPLETE")+"@"+o["scopePolicy"]),"claim extent")
    same((r["actualCalls"],r["completedCalls"],len(events),r["lastRoundCalls"]),
         (call,call,2*call,last["actualCalls"] if last else 0),"accounting")
    for k,n in total.items(): same(r[k],n,"total "+k)
    if final:
        for k,v in (final|final["values"]).items(): same(r[k],v,"attainer "+k)
        same(r["formula"],formula(final["witness"]),"presentation")
        if engine=="macro": same(read(run/"explicit-regions.json"),r["regions"],"interfaces")
        same(r["status"],"OPTIMAL" if r["objective"] else "SAT","label")
    else:
        check(r["status"]=="UNSAT" and r["objective"] is None and r["witness"] is None,"negative outcome")
    if o["expected"]:
        names={x.strip() for x in payload.decode().split("---",5)[4].split(";")}
        found=False
        for i,row in enumerate(r["expectation"]["results"]):
            check(not found and row["request"]==seq[i],"expectation scope")
            pool,hist=all_graphs(raw,payload,seq[i],mode,implicit)
            limit=o["b"] if search=="fixed" else scope(p,seq[i])[0]
            best=max((v[1] for v in pool if v[0]<=limit),default=None)
            matches_text=[g for k,score,_,g in pool if k<=limit and score==best and formula(g) in names]
            same((row["visited"],row["gains"],row["b"]),(sum(hist.values()),best,limit),"text enumeration")
            found=bool(matches_text)
            check(row["match"] in matches_text if found else row["match"] is None,"text match")
            controls+=1
        check(found or controls==len(seq),"incomplete text enumeration")
        same(r["expectation"]["status"],"HIT" if found else "EXHAUSTED","match status")
    same(r["controlCalls"],controls,"control calls")
    return dict(status=r["status"],calls=call,models=len(models),replayed=replayed,histograms=stats,
                proofLevel="source-enumerated" if pool is not None else "conditional-on-decisions",
                correspondence="complete canonical schema",deltas=deltas,scopeSequence=tested)
