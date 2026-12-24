"""Progressive exact learning on the original final allocation."""
from hashlib import sha256
import json
import sys
from pathlib import Path
from time import monotonic_ns

from . import frontend, domain, rectangles, active_bounds, retention
from .backends import Worker, MissingDecision, ROOT
from .encoding import construct, recover
from .gates import verify_segment


def data(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()


def digest(content):
    return sha256(content).hexdigest()


def save(path,x):
    path.write_bytes(data(x)+b"\n")


def append(path,x):
    with path.open("ab") as file:
        file.write(data(x)+b"\n")


def require(ok,why):
    if not ok: raise MissingDecision("CHECK_FAILED",why)


def build_id():
    files=sorted(Path(__file__).resolve().parent.glob("*.py"))
    return digest(b"".join((p.name+":"+digest(p.read_bytes())+"\n").encode() for p in files))


KINDS=("FEASIBLE","EXTEND","DELTA","LEVEL","CAPPED","REWARD")
CLOCKS=("buildNs","cnfNs","loadNs","appendNs","solveNs","transportNs","verifyNs")
COUNTS=("logicalQueries","staticDischarges","reusedProofs","actualCalls","returnedCalls",
        "completedCalls","verifiedCalls","baseBuilds","baseLoads","solverInstances","baseVars",
        "baseClauses","appendBatches","addedVars","addedClauses","assumptions","loadConflicts")
CALLS=("actualCalls","returnedCalls","completedCalls","verifiedCalls")


class Monitor:
    """Measure Python rendering entries and the loading of translation classes."""
    def __init__(self):
        self.renders=0
        self.last=sys.getprofile()
        self.tool=None
        if hasattr(sys,"monitoring"):
            mon=sys.monitoring
            for i in range(5,-1,-1):
                if mon.get_tool(i) is None:
                    mon.use_tool_id(i,"cnf-render-audit")
                    self.tool=i
                    mon.register_callback(i,mon.events.PY_START,self.entry)
                    mon.set_events(i,mon.events.PY_START)
                    return
        sys.setprofile(self.profile)

    def entry(self,code,*_):
        if code.co_name=="alloy": self.renders+=1
        else: return sys.monitoring.DISABLE

    def profile(self,frame,event,arg):
        if event=="call" and frame.f_code.co_name=="alloy": self.renders+=1
        if self.last: self.last(frame,event,arg)

    def finish(self,path):
        if self.tool is None: sys.setprofile(self.last)
        else:
            mon=sys.monitoring
            mon.set_events(self.tool,0)
            mon.register_callback(self.tool,mon.events.PY_START,None)
            mon.free_tool_id(self.tool)
        deps=path/"classes.log"
        classes=deps.read_text(errors="replace") if deps.exists() else ""
        counts=dict(alloyRenderCalls=self.renders,alloyParseCalls=classes.count(".CompUtil "),
                    kodkodTranslateCalls=classes.count(".TranslateAlloyToKodkod "))
        save(path/"monitor.json",counts)
        require(not any(counts.values()),"unexpected legacy translation")
        return counts


class Run:
    def __init__(self,path,timeout_ms):
        self.begin=monotonic_ns()
        self.deadline=self.begin+timeout_ms*10**6
        self.path=path
        self.events=path/"events.jsonl"
        self.events.touch(exist_ok=False)
        self.intent=path/"intent.jsonl"
        self.intent.touch(exist_ok=False)
        self.worker=Worker(path/"worker.log")
        self.command=dict(protocol="prefix-cnf-4-retention",build=build_id(),semantics="atlas-release",scopePolicy="final-scope",
                     engine="macro",fallback=False,timeoutMs=timeout_ms,limits=rectangles.limits())
        save(path/"command.json",self.command)
        self.r=self.command|dict(steps=[],timeline=[],readNs=0,firstVerifiedNs=None,inferenceNs=0,cleanupNs=0,
                            **dict.fromkeys(CLOCKS+COUNTS,0))
        self.monitor=Monitor()
        self.stage="read"
        self.sequence=self.negatives=0
        self.stats=None

    def phase(self,name,start,key=None,end=None,query=None,seq=None):
        stop=self.elapsed() if end is None else end
        step=0 if name in ("read","inference","cleanup") else self.layout["step"]
        self.r["timeline"].append(dict(phase=name,step=step,logicalQuery=query,messageSeq=seq,
                                       beginNs=start,endNs=stop))
        cost=stop-start
        if key:
            if step: self.add(key,cost)
            else: self.r[key]=cost
        return cost

    def elapsed(self):
        return monotonic_ns()-self.begin

    def time_check(self):
        if monotonic_ns()>=self.deadline: raise MissingDecision("TIMEOUT","learning deadline")

    def add(self,key,v=1):
        self.r[key]+=v
        self.stats[key]+=v

    def counted(self,key):
        self.add(key)
        self.by[self.kind][1+CALLS.index(key)]+=1

    def segment(self):
        c=self.program.c
        start=self.high+1
        raw,count=c.cnf(start)
        verify_segment(c,start,raw,count)
        self.pending=(raw,count,start,len(c.defs)-1)
        return raw,count

    def exchange(self,op,body=b"",count=0):
        self.stage=op
        self.time_check()
        start=self.elapsed()
        if op=="BEGIN": self.worker.launch()
        growing=op in ("BEGIN","APPEND")
        ask=op=="ASK"
        self.sequence+=1
        top=len(self.program.c.defs)-1
        require(growing==(top>self.high),"cursor drift")
        file=None
        if growing:
            sealed,n,first,last=self.pending
            require(body is sealed and (count,self.high+1,top)==(n,first,last),"unverified segment")
            self.pending=None
            path=self.folder/f"{self.sequence}.cnf"
            require(path.write_bytes(body)==len(body),"incomplete segment write")
            file=path.relative_to(self.path).as_posix()
        elif ask: file=body.decode()
        hashed=digest(body)
        call=self.r["actualCalls"]+1 if ask else 0
        self.time_check()
        sample=self.elapsed()
        remaining=self.deadline-self.begin-sample
        if remaining<=0: raise MissingDecision("TIMEOUT","dispatch deadline")
        budget=max(1,remaining//10**6)
        header=[op,self.rid,self.sid,self.layout["step"],self.layout["slots"],self.sequence,call,
                self.base,self.chain,self.high+1 if growing else 0,top,count,hashed,budget]
        stamp=self.elapsed()
        append(self.events,dict(event="START",atNs=stamp,startedNs=start,header=header,budgetMs=budget,budgetAtNs=sample,payload=file))
        def sent():
            append(self.intent,dict(event="FLUSH",op=op,seq=self.sequence,session=self.sid,atNs=self.elapsed()))
            if ask: self.counted("actualCalls")
        try:
            self.time_check()
            response=self.worker.execute(header,body,self.deadline,sent)
        except Exception as err:
            append(self.events,dict(event="FAILURE",atNs=self.elapsed(),error=str(err)))
            raise
        now=self.elapsed()
        self.phase(op,start,end=now,seq=self.sequence,
                   query=self.stats["logicalQueries"] if op in ("APPEND","ASK") else None)
        append(self.events,response|dict(event="RETURN",atNs=now))
        status=response["status"]
        if ask: self.counted("returnedCalls")
        work=response["workNs"]
        require(type(work) is int and 0<=work<=now-stamp,"worker clock")
        require(type(response["index"]) is int and (status=="LOAD_CONFLICT" or response["index"]==0),
                "conflict index")
        self.add("transportNs",now-start-work)
        self.add({"ASK":"solveNs","BEGIN":"loadNs","APPEND":"appendNs","END":"transportNs"}[op],work)
        if status in ("TIMEOUT","UNKNOWN"): raise MissingDecision(status,"SAT4J "+op)
        if ask:
            require(status in ("SAT","UNSAT"),"decision frame")
            ids=response["assignment"]
            require(type(ids) is list and all(type(x) is int and x!=0 for x in ids) and [abs(x) for x in ids]==(self.ids if status=="SAT" else []),"invalid input coverage")
            self.counted("completedCalls")
        else:
            if status=="LOAD_CONFLICT":
                require(op=="BEGIN" and count-len(self.program.c.facts)<response["index"]<=count,"invalid load conflict")
                self.add("loadConflicts")
            else: require(status=="OK","session acknowledgement")
        if status in ("LOAD_CONFLICT","UNSAT"): self.negatives+=1
        if op=="BEGIN":
            self.add("solverInstances")
            self.add("baseLoads")
        elif op=="APPEND":
            self.chain=digest((self.chain+hashed).encode())
            self.add("appendBatches")
            self.add("addedVars",top-self.high)
            self.add("addedClauses",count)
        self.high=top
        self.time_check()
        return response

    def begin_prefix(self):
        self.history=[]
        self.locks=[]
        self.high=0
        self.stats=dict.fromkeys(COUNTS+CLOCKS,0)
        self.by={k:[0]*5 for k in KINDS}
        self.stage="construct"
        before=self.elapsed()
        try:
            self.program=construct(self.p,self.a,self.layout["w"],self.time_check)
            self.add("baseBuilds")
        finally: self.phase("build",before,"buildNs")
        c=self.program.c
        c.poll()
        self.ids=list(c.inputs.values())
        require(sum(k.startswith("port/") for k in c.inputs)==self.layout["estimatedPorts"],"ports")
        self.program.seal()
        self.levels=self.program.levels
        require([x["priority"] for x in self.levels]==self.f["ranks"],"rank registration")
        goals=dict(levels=self.levels,terms=list(self.program.terms.values()))
        save(self.folder/"goals.json",goals)
        self.stage="base CNF"
        before=self.elapsed()
        try:
            raw,count=self.segment()
            self.chain=self.base=digest(raw)
            info=dict(requestId=self.rid,allocation=self.a,layout=self.layout,baseHash=self.base,
                      descriptor=digest(data(c.descriptor())),goals=digest(data(goals)),inputs=c.inputs)
            self.sid=digest(data(info))
            save(self.folder/"manifest.json",info|dict(sessionId=self.sid))
            self.add("baseVars",len(c.defs)-1)
            self.add("baseClauses",count)
        finally: self.phase("base",before,"cnfNs")
        self.conflict=self.exchange("BEGIN",raw,count)["status"]=="LOAD_CONFLICT"
        require(not self.conflict or not self.prev or self.prev["gains"] is None,
                "base contradiction despite feasible previous prefix")

    def check_sat(self,program,q,ids,assumptions):
        c=program.c
        require(c.frozen and program.sealed and self.high==len(c.defs)-1 and
                all(type(x) is int and 0<abs(x)<=self.high for x in assumptions),"unconfirmed cursor")
        bit=c.evaluate(i for i in ids if i>0)
        require(all(bit(x) for x in assumptions),"unsatisfied assumption")
        graph,measured=recover(program,self.a,bit)
        values=domain.verify(self.p,self.a,graph,checkpoint=self.time_check)
        require(all(values[k]==v for k,v in measured.items()),"recovered scores")
        m=values["operatorAll"]
        require(self.f["k"]<m<=q["m"] and (q["after"] is None or m>q["after"]),"active slice")
        gain=values["gains"]
        rank=len(q["locks"])
        require(gain[:rank]==q["locks"] and (q["threshold"] is None or gain[rank]>=q["threshold"])
                and (q["incumbent"] is None or gain>q["incumbent"]),"score predicate")
        b=q["layer"]
        if b:
            require(gain[0]>=b["t"] and (b["cap"] is None or values["Eall"]<=b["cap"])
                    and values["Eall"]==-gain[1] and m<=b["maxLive"],"retention slice")
            ids=graph["names"]|{f"x{j}":j for j in range(self.p["n"])}
            reachable={graph["root"]}
            pending=list(reachable)
            while pending:
                u=pending.pop()
                for v in graph["nodes"][u][1]:
                    if v not in reachable:
                        pending.append(v)
                        reachable.add(v)
            actual=sum(ids[u] in reachable and ids[v] in graph["nodes"][ids[u]][1]
                       for u,v in self.f["retention"]["pairs"])
            require(actual==gain[0],"pair sum vs concrete membership")
        return dict(witness=graph,values=values,fromCall=self.r["actualCalls"])

    def decide(self,kind,locks=(),threshold=None,layer=None):
        self.kind=kind
        self.add("logicalQueries")
        self.by[kind][0]+=1
        self.time_check()
        self.stage="predicate"
        start=self.elapsed()
        query=self.stats["logicalQueries"]
        base=layer["base"] if layer else kind
        q=dict(kind=kind,layer=layer,m=self.layout["slots"],step=self.layout["step"],locks=list(locks),
               threshold=threshold,after=self.prev["m"] if base in ("EXTEND","DELTA") else None,
               incumbent=self.prev["gains"] if base=="DELTA" else None)
        area=active_bounds.region(self.f,0,"global") if q["after"] is None else (
             active_bounds.region(self.f,q["after"]+1,"difference"))
        reference=next((j for j,v in enumerate(self.history,1) if v["query"]==q),None)
        inc=None
        try:
            assumptions=[] if self.conflict else self.program.query_literals(q,self.f["retention"])
            c=self.program.c
            if self.high<len(c.defs)-1: inc=self.segment()
        finally: self.phase("plan",start,"cnfNs",query=query)
        planned="LOAD_CONFLICT" if self.conflict else "FALSE" if -1 in assumptions else "REUSE" if reference else "ASK"
        append(self.intent,dict(event="PLAN",request=self.rid,session=self.sid,seq=self.sequence+1,
               query=q,hash=digest(data(q)),k=self.f["k"],action=planned,atNs=self.elapsed(),
               gates=len(c.defs)-1-self.high,proofIds=self.f["proofIds"]))
        if inc: self.exchange("APPEND",*inc)
        candidate=call=None
        if self.conflict or -1 in assumptions:
            action="LOAD_CONFLICT" if self.conflict else "FALSE"
            self.add("staticDischarges")
        elif reference:
            action="REUSE"
            self.add("reusedProofs")
            candidate=self.history[reference-1]["candidate"]
        else:
            action="ASK"
            payload=" ".join([digest(data(q)),*map(str,assumptions)]).encode()
            self.add("assumptions",len(assumptions))
            result=self.exchange("ASK",payload)
            call=self.r["actualCalls"]
        self.stage="verify"
        start=self.elapsed()
        try:
            if call:
                if result["status"]=="SAT":
                    candidate=self.check_sat(self.program,q,result["assignment"],assumptions)
                self.counted("verifiedCalls")
        finally:
            cost=self.phase("verify",start,"verifyNs",query=query)
        checked=self.elapsed()
        if candidate and self.r["firstVerifiedNs"] is None: self.r["firstVerifiedNs"]=checked
        row=dict(query=q,action=action,call=call,reference=reference,status="SAT" if candidate else "UNSAT",
                 assumptions=assumptions,cursor=self.high,chain=self.chain,region=active_bounds.evidence(area),
                 candidate=candidate,verifyNs=cost,checkedNs=checked)
        self.history.append(row)
        append(self.folder/"queries.jsonl",row)
        self.time_check()
        return candidate

    def first(self,base):
        """B07, B09. A capped miss normally requires the unbounded predicate."""
        self.transfer=None
        self.attained=False
        f=self.f
        s=f["retention"]
        m=self.layout["slots"]
        if s["enabled"]:
            mu=max(f["M"],f["k"]+1,self.prev["m"]+1 if self.prev else 0)
            target=retention.ceiling(f,m)
            while target>=s["lower"]:
                capped=retention.layer(f,base,m,mu,target,True)
                hit=self.decide("CAPPED",layer=capped)
                if not hit:
                    if (s["hereditary"] and base!="DELTA" and m>=s["internal"] and
                        capped["full"] and capped["cap"]>=s["P"]):
                        last=self.history[-1]
                        require(last["status"]=="UNSAT","saturation premise")
                        self.transfer=dict(step=self.layout["step"],m=m,session=self.sid,parent=f["proofIds"][-1],
                              P=target,bound=target-1,projectedCost=target,source=len(self.history),
                              query=last["query"],checkedNs=last["checkedNs"],chain=last["chain"])
                        f.update(transferred=target-1,proofIds=f["proofIds"]+[digest(data(self.transfer))])
                    else:
                        hit=self.decide("REWARD",layer=retention.layer(f,base,m,mu,target,False))
                if hit:
                    require(hit["values"]["gains"][0]==target,"reward attainment")
                    self.attained=True
                    return hit
                target-=1
        return self.decide(base)

    def lex(self,seed):
        # A positive difference is only an attainer. All LEVEL queries use the entire prefix.
        locks=[]
        ceiling=active_bounds.optimistic(self.f,active_bounds.floor(self.f))
        for i,row in enumerate(self.levels):
            hi=row["hi"]
            if ceiling[i] is not None: hi=min(hi,ceiling[i])
            if self.attained:
                if i==0:hi=seed["values"]["gains"][0]
                else:hi=-retention.price(self.f,locks[0],max(self.f["M"],self.f["k"]+1))[0]
            lo=seed["values"]["gains"][i]
            require(lo<=hi,"unsound ceiling")
            initial=hi
            reason="BOUND_MET" if lo==hi else "BISECTION"
            while lo<hi:
                mid=(lo+hi+1)//2
                hit=self.decide("LEVEL",locks,mid)
                if hit is None:
                    hi=mid-1
                else:
                    seed=hit
                    lo=seed["values"]["gains"][i]
                    require(lo<=hi,"decision exceeds ceiling")
            self.locks.append(dict(rank=i,initial=initial,value=lo,reason=reason,
                                   proofIds=self.f["proofIds"],attainer=seed["fromCall"]))
            locks.append(lo)
        return seed

    def inherit(self,best):
        val=domain.verify(self.p,self.a,best["witness"],checkpoint=self.time_check)
        require(val==best["values"] and val["operatorAll"]<=self.prev["m"]<self.layout["slots"]
                and best["fromCall"]==self.prev["fromCall"] and val["gains"]==self.prev["gains"],
                "inherited attainer")
        self.time_check()

    def execute(self,request):
        self.time_check()
        opening=self.elapsed()
        raw,trace,self.p=frontend.load(request)
        (self.path/"request.json").write_bytes(raw)
        (self.path/"input.trace").write_bytes(trace)
        p=self.p
        self.r.update({k:p[k] for k in ("B","budget","sourceHash","requestHash")})
        self.a=domain.allocate(p)
        self.r.update(normalized=domain.normalize(p["traces"]),effectiveScope=self.a["effective"])
        self.rid=digest(data([p["sourceHash"],p["requestHash"],self.command]))
        self.phase("read",opening,"readNs")
        self.stage="inference"
        start=self.elapsed()
        try:
            bd=domain.bound(p,self.a,self.time_check)
            save(self.path/"bounds.json",dict(allocation=self.a,bounds=active_bounds.evidence(bd)))
            self.f=active_bounds.derive(p,self.a,bd)
            save(self.path/"target.json",active_bounds.evidence(self.f))
        finally: self.phase("inference",start,"inferenceNs")
        self.time_check()
        if self.f["impossible"]: return None,"CONFLICT"
        m=rectangles.start(self.f)
        self.f["k"]=m-1
        best=self.prev=None
        while True:
            self.time_check()
            step=len(self.r["steps"])+1
            self.stage="layout"
            self.layout=rectangles.layout(p,self.a,step,m)
            self.folder=self.path/f"step-{step}-{m}"
            self.folder.mkdir()
            before=self.r["actualCalls"]
            self.begin_prefix()
            seed=self.first("FEASIBLE" if not self.prev else "DELTA" if best else "EXTEND")
            inherited=seed is None and best is not None
            cost=0
            if inherited:
                self.stage="inherit"
                start=self.elapsed()
                try: self.inherit(best)
                finally: cost=self.phase("inherit",start,"verifyNs")
            elif seed:
                best=self.lex(seed)
            self.exchange("END")
            prior=self.f["k"]
            exclusion=None
            if best is None:
                first=self.history[-1]
                require(first["status"]=="UNSAT" and
                        (first["query"]["kind"]=="FEASIBLE" and step==1 or
                         first["query"]["kind"]=="EXTEND" and first["query"]["after"]==prior==m-1),
                        "incomplete prefix exclusion")
                exclusion=dict(request=self.rid,root=self.f["proofIds"][0],parent=self.f["proofIds"][-1],
                               old=prior,m=m,session=self.sid,closedAt=self.sequence,
                               decision={k:first[k] for k in ("query","status","action","call","reference",
                                         "chain","cursor","assumptions")})
                self.f.update(k=m,proofIds=self.f["proofIds"]+[digest(data(exclusion))])
            self.program=self.history=self.levels=None
            vector=best["values"]["gains"] if best else None
            residual=active_bounds.outside(self.f,m,vector)
            self.prev=dict(transfer=self.transfer,step=step,m=m,kBefore=prior,kAfter=self.f["k"],emptyProof=exclusion,after=self.prev["m"] if self.prev else None,gains=vector,
                           fromCall=best["fromCall"] if best else None,calls=self.r["actualCalls"]-before,
                           inherited=inherited,inheritNs=cost,outside=active_bounds.evidence(residual),stats=self.stats,
                           byKind=self.by,locks=self.locks,M_lb=self.f["M"],D_lb=self.f["D"],E_lb=self.f["E"],
                           proofIds=self.f["proofIds"],w=self.layout["w"],s=p["B"],effectiveScope=self.a["effective"],
                           C=self.f["C"])
            self.r["steps"].append(self.prev)
            save(self.folder/"result.json",self.prev)
            if residual["reason"]!="OPEN": return best,residual["reason"]
            require(m<self.f["C"],"nonprogress")
            m+=1


def solve(request,output,timeout_ms=120000):
    if type(timeout_ms) is not int or timeout_ms<=0:
        raise ValueError("positive integer deadline required")
    path=Path(output).resolve()
    for name in ("datasets","results","artifacts"):
        if path.is_relative_to((ROOT/name).resolve()):
            raise ValueError("choose a new directory outside archived inputs and evidence")
    if Path(request).resolve().is_relative_to(path): raise ValueError("request inside output")
    path.mkdir(parents=True,exist_ok=False)
    run=Run(path,timeout_ms)
    state=run.r
    problem=None
    try:
        best,reason=run.execute(request)
    except Exception as error:
        problem=error
    finally:
        start=run.elapsed()
        if problem is None: run.stage="cleanup"
        try: run.worker.close(run.deadline,abort=problem is not None)
        except Exception as error: problem=error
        try: state.update(run.monitor.finish(path))
        except Exception as error: problem=error
        run.phase("cleanup",start,"cleanupNs")
    elapsed=run.elapsed()
    if elapsed>=timeout_ms*10**6:
        problem=MissingDecision("TIMEOUT","total deadline including cleanup")
    state.update(proofNs=elapsed if problem is None else None,elapsedNs=elapsed,objective=None,gains=None,directions=None,witness=None,diagnostic=None,
                 certificate=None,proofLevel=None,domain=None,uncovered=["unproved"])
    state["failedStage"]=run.stage if problem is not None else None
    if problem is not None:
        if isinstance(problem,(MemoryError,OverflowError,RecursionError)): status="CAPACITY"
        elif isinstance(problem,(MissingDecision,frontend.Rejected)): status=problem.status
        elif isinstance(problem,(OSError,UnicodeError)) and "B" not in state: status="INVALID_INPUT"
        else: status="CHECK_FAILED"
        state["partial"]=run.stats
        state.update(status=status,diagnostic=type(problem).__name__+" "+str(problem))
    else:
        state.update(status="OPTIMAL" if best else "UNSAT",domain="COMPLETE@final-scope",uncovered=[],
                     proofLevel="conditional-on-decisions" if run.negatives else "no-negative-decision",
                     certificate=dict(proofIds=run.f["proofIds"],
                         excluded=[0,run.f["C"] if run.f["impossible"] else run.f["k"]],reason=reason,fromCall=best["fromCall"] if best else None))
        if best:
            state.update(witness=best["witness"])
            state.update({key:best["values"][key] for key in ("objective","directions","gains")})
    save(path/"result.json",state)
    save(path/"end.json",dict(elapsedNs=elapsed,closed=True,resultHash=digest((path/"result.json").read_bytes()),
                              eventsHash=digest(run.events.read_bytes()),intentHash=digest(run.intent.read_bytes())))
    return state
