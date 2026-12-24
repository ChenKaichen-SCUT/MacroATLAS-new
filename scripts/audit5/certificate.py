"""Replay one prefix proof against an external request, without dispatch."""
from pathlib import Path
import json
from . import active, retention as ret
from .source import (read_bytes, truth, verify_graph, gains, Invalid, check, sha,
                     unique, decimal, WS, envelope_fields)
from .model import allocation, validate_model, read, normalize, same, canonical, encoded, construct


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
    return dict(protocol=active.VERSION,build=active.build_id(),semantics="atlas-release",engine="macro",fallback=False,
                scopePolicy="final-scope",timeoutMs=timeout,limits=active.limits())


def natural(z):
    return type(z) is int and z>=0


KINDS=("FEASIBLE","EXTEND","DELTA","LEVEL","CAPPED","REWARD")
CLOCKS=("buildNs","cnfNs","loadNs","appendNs","solveNs","transportNs","verifyNs")
COUNTS=("logicalQueries","staticDischarges","reusedProofs","actualCalls","returnedCalls",
        "completedCalls","verifiedCalls","baseBuilds","baseLoads","solverInstances","baseVars",
        "baseClauses","appendBatches","addedVars","addedClauses","assumptions","loadConflicts")


def account(run,r,timeout):
    same(read(run/"end.json"),dict(elapsedNs=r["elapsedNs"],closed=True,
         resultHash=sha((run/"result.json").read_bytes()),eventsHash=sha((run/"events.jsonl").read_bytes()),intentHash=sha((run/"intent.jsonl").read_bytes())),"seal")
    if r["status"] not in ("OPTIMAL","UNSAT"):
        check(all(r[k] is None for k in ("objective","directions","gains","witness","certificate","proofLevel","domain","proofNs"))
              and r["uncovered"] and r["diagnostic"],"incomplete claim")
        raise Invalid("incomplete "+r["status"])
    check(natural(r["elapsedNs"]) and r["elapsedNs"]<timeout*10**6,"deadline")
    for k in (*CLOCKS,"cleanupNs","inferenceNs","readNs",*COUNTS):
        check(natural(r[k]),k)
    check(sum(r[k] for k in (*CLOCKS,"cleanupNs","inferenceNs","readNs"))<=r["elapsedNs"],"phase overlap")
    return lines(run/"events.jsonl") if (run/"events.jsonl").stat().st_size else []


def verify(request,run,*,timeout_ms,exhaustive=False,snapshots=None):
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
    rid=sha(canonical([p["sourceHash"],p["requestHash"],command]))
    r=read(run/"result.json")
    expect=command|{k:p[k] for k in ("sourceHash","requestHash","budget","B","normalized")}
    for k,x in expect.items(): same(r[k],x,k)
    ev=account(run,r,timeout_ms)
    marks=iter(lines(run/"intent.jsonl") if (run/"intent.jsonl").stat().st_size else [])
    a,bd=allocation(p,p["B"],run)
    f=active.derive(p,a,bd)
    same(read(run/"target.json"),active.wire(f),"source global facts")
    if not f["impossible"]: f["k"]=f["M"]-1
    pool=truth(p,p["B"])[0] if exhaustive else None
    if exhaustive:
        for *_,g in pool:
            actual=verify_graph(p,p["B"],g)
            check(not f["impossible"] and actual["operatorAll"]>=f["M"],"static exclusion")
            d=sum(len(set(xs))==2 for _,xs in g["nodes"])
            check(d>=f["D"] and d+actual["operatorAll"]>=f["E"],"static cost")
    cursor=seq=negative=0
    last=0
    timeline=r["timeline"]
    check(type(timeline) is list,"timeline")
    phases=iter(timeline)
    def take(name,step=0,query=None,seq=None,window=None):
        nonlocal last
        item=next(phases,None)
        check(type(item) is dict,"missing phase "+name)
        begin,end=item["beginNs"],item["endNs"]
        same(item,dict(phase=name,step=step,logicalQuery=query,messageSeq=seq,
                       beginNs=begin,endNs=end),"phase identity "+name)
        check(natural(begin) and natural(end) and last<=begin<=end<=r["elapsedNs"],"phase window "+name)
        if window is not None:same([begin,end],window,"wire window "+name)
        last=end
        return end-begin
    reading=take("read")
    inferring=take("inference")
    first=prev=best=None
    steps=[]
    files={"request.json","input.trace","command.json","bounds.json","target.json","result.json",
           "end.json","events.jsonl","intent.jsonl"}
    if ev: files.update(["worker.log","classes.log"])
    totals={k:0 for k in (*COUNTS,*CLOCKS)}
    monitor=read(run/"monitor.json")
    files.add("monitor.json")
    classes=(run/"classes.log").read_text(errors="replace") if ev else ""
    if ev: check("org.sat4j.minisat.SolverFactory " in classes,"solver load")
    same(monitor,dict(alloyRenderCalls=0,alloyParseCalls=classes.count(".CompUtil "),
                      kodkodTranslateCalls=classes.count(".TranslateAlloyToKodkod ")),"runtime dependencies")
    check(not any(monitor.values()),"disabled translation")
    def witness(cand,m,q=None):
        g=cand["witness"]
        val=verify_graph(p,p["B"],g)
        check(val["structural"] and all(val["samples"]) and f["k"]<val["operatorAll"]<=m,"source witness")
        score=gains(val["objective"],val["directions"])
        same(cand["values"],val|dict(gains=score),"concrete scores")
        if q is not None: check(active.accepts((val["binaryReach"],score,None,g),q),"slice")
        return list(score)

    while not f["impossible"]:
        m=active.next_step(f,prev)
        index=len(steps)+1
        folder=f"step-{index}-{m}"
        sd=run/folder
        files.update(folder+"/"+name for name in ("queries.jsonl","goals.json","result.json","manifest.json"))
        pending=iter(lines(sd/"queries.jsonl"))
        layout=active.physical(p,a,dict(m=m,step=index))
        pr=construct(p,a,layout["w"])
        c=pr.c
        levels=pr.levels
        check(sum(k.startswith("port/") for k in c.inputs)==layout["estimatedPorts"] and
              sum(k.startswith("label/") for k in c.inputs)==m*len(p["ops"]),"physical bits")
        same([lv["priority"] for lv in levels],f["ranks"],"ranks")
        goals=dict(levels=levels,terms=list(pr.terms.values()))
        same(read(sd/"goals.json"),goals,"goals")
        base,count=encoded(c)
        bh=chain=sha(base)
        desc=dict(inputs=c.inputs,definitions=tuple(c.defs),assertions=c.facts)
        info=dict(requestId=rid,allocation=a,layout=layout,baseHash=bh,
                  descriptor=sha(canonical(desc)),goals=sha(canonical(goals)),inputs=c.inputs)
        sid=sha(canonical(info))
        same(read(sd/"manifest.json"),info|dict(sessionId=sid),"identity")
        saved=read(sd/"result.json")
        stats={k:0 for k in totals}
        stats["buildNs"]=take("build",index)
        stats["cnfNs"]=take("base",index)
        by={k:[0,0,0,0,0] for k in KINDS}
        stats.update(baseBuilds=1,baseLoads=1,solverInstances=1,baseVars=len(c.defs)-1,baseClauses=count)
        high=0
        before=cursor

        def exchange(op,payload,number=0,call=0):
            nonlocal seq,last,chain,high,negative
            top=len(c.defs)-1
            check(top-1<=active.limits()["GATE_LIMIT"],"gate cap")
            growing=op in ("BEGIN","APPEND")
            check(growing==(top>high),"gate prefix")
            a0,b=ev[2*seq:2*seq+2]
            seq+=1
            budget=a0["budgetMs"]
            stamp=a0["atNs"]
            sample=a0["budgetAtNs"]
            check(natural(budget) and natural(stamp) and natural(sample) and natural(a0["startedNs"]) and
                  last<=a0["startedNs"]<=sample<=stamp<=b["atNs"]<=r["elapsedNs"],"sequence clock")
            same(budget,max(1,(timeout_ms*10**6-sample)//10**6),"budget sampling")
            take(op,index,stats["logicalQueries"] if op in ("APPEND","ASK") else None,
                 seq,[a0["startedNs"],b["atNs"]])
            path=None
            if growing:
                path=f"{folder}/{seq}.cnf"
                files.add(path)
                check((run/path).read_bytes()==payload,"all clauses through cursor")
            elif op=="ASK": path=payload.decode()
            header=[op,rid,sid,index,m,seq,call,bh,chain,high+1 if growing else 0,top,number,sha(payload),budget]
            key=sha((" ".join(map(str,header))+" "+str(len(payload))).encode())
            same(a0,dict(event="START",atNs=stamp,startedNs=a0["startedNs"],budgetMs=budget,budgetAtNs=sample,header=header,payload=path),"request frame")
            written=next(marks)
            tick=written["atNs"]
            check(natural(tick) and stamp<=tick<=b["atNs"],"write time")
            same(written,dict(atNs=tick,event="FLUSH",seq=seq,session=sid,op=op),"flush")
            work=b["workNs"]
            check(natural(work) and natural(b["atNs"]) and stamp+work<=b["atNs"],"worker cost")
            last=b["atNs"]
            stats["transportNs"]+=last-a0["startedNs"]-work
            stats[{"BEGIN":"loadNs","APPEND":"appendNs","ASK":"solveNs","END":"transportNs"}[op]]+=work
            status=b["status"]
            conflict=status=="LOAD_CONFLICT"
            if conflict:
                check(op=="BEGIN" and natural(b["index"]) and number-len(c.facts)<b["index"]<=number,"conflict")
                stats["loadConflicts"]+=1
            if op=="ASK":
                check(status in ("SAT","UNSAT"),"incomplete ASK")
            else: check(conflict or status=="OK","session acknowledgement")
            if conflict or status=="UNSAT": negative+=1
            same(b,dict(event="RETURN",atNs=last,reply=key,status=status,workNs=work,
                 index=b["index"] if conflict else 0,assignment=b["assignment"] if status=="SAT" else []),"response")
            if op=="APPEND":
                chain=sha((chain+sha(payload)).encode())
                stats["appendBatches"]+=1
                stats["addedVars"]+=top-high
                stats["addedClauses"]+=number
            high=top
            return b

        conflict=exchange("BEGIN",base,count)["status"]=="LOAD_CONFLICT"
        check(not (conflict and best),"load conflict after attainer")
        locks_record=[]
        history=[]
        def decide(kind,locks=None,mid=None,layer=None):
            nonlocal cursor,last,first
            basekind=layer["base"] if layer else kind
            pred=dict(kind=kind,m=m,step=index,locks=list(locks or []),threshold=mid,layer=layer,
                      after=prev["m"] if basekind in ("EXTEND","DELTA") else None,
                      incumbent=prev["gains"] if basekind=="DELTA" else None)
            row=next(pending,None)
            check(row is not None,"missing logical query")
            stats["logicalQueries"]+=1
            stats["cnfNs"]+=take("plan",index,stats["logicalQueries"])
            by[kind][0]+=1
            reference=next((j for j,q in enumerate(history,1) if q["query"]==pred),None)
            literals=[] if conflict else active.predicate(pr,pred,f)
            planned=next(marks)
            at=planned["atNs"]
            check(natural(at) and last<=at<=r["elapsedNs"],"intent time")
            last=at
            planned_action="LOAD_CONFLICT" if conflict else "FALSE" if -1 in literals else "REUSE" if reference else "ASK"
            same(planned,dict(event="PLAN",request=rid,session=sid,seq=seq+1,query=pred,
                 hash=sha(canonical(pred)),k=f["k"],atNs=at,action=planned_action,
                 gates=len(c.defs)-1-high,proofIds=f["proofIds"]),"intent")
            if len(c.defs)-1>high:
                exchange("APPEND",*encoded(c,high+1))
            call=None
            if conflict or -1 in literals:
                action="LOAD_CONFLICT" if conflict else "FALSE"
                sat=False
                stats["staticDischarges"]+=1
            elif reference:
                action="REUSE"
                sat=history[reference-1]["status"]=="SAT"
                same(row["candidate"],history[reference-1]["candidate"],"reused witness")
                stats["reusedProofs"]+=1
            else:
                action="ASK"
                cursor+=1
                call=cursor
                for j,k in enumerate(("actualCalls","returnedCalls","completedCalls","verifiedCalls"),1):
                    stats[k]+=1
                    by[kind][j]+=1
                stats["assumptions"]+=len(literals)
                payload=" ".join([sha(canonical(pred)),*map(str,literals)]).encode()
                b=exchange("ASK",payload,call=call)
                sat=b["status"]=="SAT"
                validate_model(pr,b,row["candidate"],literals)
                if snapshots is not None: snapshots(call,pr,literals,sat)
            cand=row["candidate"]
            check(sat==(cand is not None),"SAT payload")
            cost=take("verify",index,stats["logicalQueries"])
            check(natural(row["checkedNs"]) and last<=row["checkedNs"]<=r["elapsedNs"],"verification order")
            last=row["checkedNs"]
            stats["verifyNs"]+=cost
            area=active.region(f,pred["after"]+1,"difference") if pred["after"] is not None else active.region(f,0,"global")
            same(row,dict(query=pred,action=action,reference=reference,call=call,cursor=high,chain=chain,
                 assumptions=literals,region=active.wire(area),status="SAT" if sat else "UNSAT",candidate=cand,
                 verifyNs=cost,checkedNs=last),"query record")
            history.append(row)
            if sat:
                if first is None: first=last
                witness(cand,m,pred)
                same(cand,dict(witness=cand["witness"],values=cand["values"],
                     fromCall=call if call else history[reference-1]["candidate"]["fromCall"]),"provenance")
            if exhaustive: check(sat==any(active.accepts(x,pred) for x in pool),"decision vs source truth")
            return cand

        basekind="FEASIBLE" if prev is None else "EXTEND" if best is None else "DELTA"
        seed=None
        transfer=None
        cert=f["retention"]
        if cert["enabled"]:
            for target in range(ret.scope_bound(f,m),cert["lower"]-1,-1):
                past=prev["m"] if prev else None
                seed=decide("CAPPED",layer=ret.layer(f,m,basekind,target,True,past))
                if seed:break
                why=ret.transfer(f,prev,index,m,sid,history)
                if why:
                    transfer=why
                    f=f|dict(transferred=why["bound"],proofIds=f["proofIds"]+[sha(canonical(why))])
                    continue
                seed=decide("REWARD",layer=ret.layer(f,m,basekind,target,False,past))
                if seed:break
        attained=bool(seed)
        if not seed:seed=decide(basekind)
        inherited=seed is None and best is not None
        if inherited:
            same(witness(best,m),prev["gains"],"revalidated inheritance")
        if seed is not None:
            best=seed
            prefix=[]
            for i,level in enumerate(levels):
                upper=active.ceiling(f,i,level)
                if attained:
                    upper=best["values"]["gains"][0] if i==0 else -ret.cost(f,prefix[0],max(f["M"],f["k"]+1))[0]
                initial=upper
                begin=len(history)
                while True:
                    lower=best["values"]["gains"][i]
                    check(lower<=upper,"rank interval")
                    if lower==upper: break
                    mid=(upper+lower+1)//2
                    hit=decide("LEVEL",prefix[:],mid)
                    if hit is None: upper=mid-1
                    else: best=hit
                locks_record.append(dict(rank=i,initial=initial,value=lower,attainer=best["fromCall"],
                     proofIds=f["proofIds"],reason="BOUND_MET" if begin==len(history) else "BISECTION"))
                prefix.append(lower)
        check(next(pending,None) is None,"unconsumed query")
        vector=best["values"]["gains"] if best else None
        if exhaustive:
            attainable=[x[1] for x in pool if len(x[3]["nodes"])<=p["n"]+m]
            same(vector,max(attainable,default=None),"prefix optimum")
        duration=take("inherit",index) if inherited else 0
        stats["verifyNs"]+=duration
        exchange("END",b"")
        prior=f["k"]
        exclusion=None
        if vector is None:
            row=history[-1]
            check(prior==m-1 and row["status"]=="UNSAT" and
                  row["query"]["kind"]==("FEASIBLE" if index==1 else "EXTEND"),"exclusion coverage")
            exclusion=dict(request=rid,root=bd["root"],parent=f["proofIds"][-1],
                           old=prior,m=m,session=sid,closedAt=seq,
                           decision=dict(query=row["query"],action=row["action"],call=row["call"],
                             reference=row["reference"],assumptions=row["assumptions"],status="UNSAT",
                             chain=chain,cursor=high))
            f=f|dict(k=m,proofIds=[*f["proofIds"],sha(canonical(exclusion))])
        exterior=active.exterior(f,m,vector)
        for k in totals: totals[k]+=stats[k]
        prev=dict(transfer=transfer,step=index,m=m,kBefore=prior,kAfter=f["k"],emptyProof=exclusion,after=prev["m"] if prev else None,calls=cursor-before,
                  gains=vector,fromCall=best["fromCall"] if best else None,inherited=inherited,
                  inheritNs=duration,outside=active.wire(exterior),stats=stats,byKind=by,locks=locks_record,
                  M_lb=f["M"],D_lb=f["D"],E_lb=f["E"],s=p["B"],C=f["C"],effectiveScope=a["effective"],
                  proofIds=f["proofIds"],w=m+p["n"])
        same(saved,prev,"step proof")
        steps.append(prev)
        if exterior["reason"]!="OPEN": break
    check(next(marks,None) is None,"surplus intent")
    check(seq*2==len(ev),"surplus frames")
    if exhaustive: same(max((x[1] for x in pool),default=None),best["values"]["gains"] if best else None,"global optimum")
    cleanup=take("cleanup")
    check(next(phases,False) is False and len(timeline)==3+sum(2+step["stats"]["logicalQueries"]*2+int(step["inherited"]) for step in steps)+seq,"surplus phases")
    status="OPTIMAL" if best else "UNSAT"
    fields={k:best["values"][k] if best else None for k in ("gains","directions","objective")}
    expect.update(fields,**totals,**monitor,status=status,diagnostic=None,steps=steps,firstVerifiedNs=first,
        proofNs=r["elapsedNs"],elapsedNs=r["elapsedNs"],cleanupNs=cleanup,inferenceNs=inferring,readNs=reading,timeline=timeline,failedStage=None,
        effectiveScope=a["effective"],domain="COMPLETE@final-scope",uncovered=[],
        proofLevel="conditional-on-decisions" if negative else "no-negative-decision",
        witness=best["witness"] if best else None,certificate=dict(proofIds=f["proofIds"],
        excluded=[0,f["C"] if f["impossible"] else f["k"]],
        reason="CONFLICT" if f["impossible"] else prev["outside"]["reason"],fromCall=best["fromCall"] if best else None))
    same(r,expect,"complete result")
    check(all(not x.is_symlink() for x in run.rglob("*")),"linked evidence")
    same(sorted(x.relative_to(run).as_posix() for x in run.rglob("*") if x.is_file()),sorted(files),"inventory")
    return dict(status=status,calls=cursor,verificationScope="external-invocation",
                proofLevel="source-enumerated" if exhaustive else r["proofLevel"],**fields)
