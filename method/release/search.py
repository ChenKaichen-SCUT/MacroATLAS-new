"""Progressive exact learning on the original final allocation."""
from hashlib import sha256
import json
from pathlib import Path
from time import monotonic_ns

from . import frontend, domain, rectangles, active_bounds
from .backends import Alloy, MissingDecision, ROOT
from .encoding import construct, recover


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


def validate_return(answer):
    if answer.get("status")=="UNKNOWN":
        raise MissingDecision("UNKNOWN","undecided backend")
    if set(answer)!={"assignment","translateNs","solveNs","status"} or answer["status"] not in ("SAT","UNSAT"):
        raise MissingDecision("BACKEND_ERROR","decision schema")
    ids=answer["assignment"]
    require(all(type(t) is int and t>=0 for t in (answer["translateNs"],answer["solveNs"])),"timing")
    require(type(ids) is list and all(type(i) is int and i>=2 for i in ids)
            and ids==sorted(set(ids)) and (not ids or answer["status"]=="SAT"),"assignment")


def metrics(c,layout,count):
    ports=sum(key.startswith("port/") for key in c.inputs)
    require(ports==layout["estimatedPorts"],"port preflight")
    return layout|dict(bytes=count,inputs=len(c.inputs),portInputs=ports,gates=len(c.defs)-2,
                       temporalGates=c.temporal_count,labels=sum(key.startswith("label/") for key in c.inputs))


class Run:
    def __init__(self,path,timeout_ms):
        self.begin=monotonic_ns()
        self.deadline=self.begin+timeout_ms*10**6
        self.path=path
        self.events=path/"events.jsonl"
        self.events.touch(exist_ok=False)
        self.worker=Alloy(path/"worker.log")
        command=dict(protocol="prefix-evidence-1",semantics="atlas-release",scopePolicy="final-scope",
                     engine="macro",fallback=False,timeoutMs=timeout_ms,limits=rectangles.limits())
        save(path/"command.json",command)
        self.r=command|dict(steps=[],actualCalls=0,completedCalls=0,firstVerifiedNs=None,
                            compileNs=0,translateNs=0,solveNs=0,verifyNs=0)

    def elapsed(self):
        return monotonic_ns()-self.begin

    def time_check(self):
        if monotonic_ns()>=self.deadline:
            raise MissingDecision("TIMEOUT","learning deadline")

    def check_sat(self,program,q,ids,text):
        c=program.c
        bit=c.evaluate(set(ids).intersection(c.inputs.values()))
        header=text.split("{",1)[1].split("}")[0].split(":")[0]
        fields=[int(k[1:]) for k in header.replace(","," ").split()]
        require(ids==[i for i in fields if bit(i)],"declared assignment")
        graph,measured=recover(program,self.a,bit)
        values=domain.verify(self.p,self.a,graph,checkpoint=self.time_check)
        require(all(values[k]==v for k,v in measured.items()),"recovered scores")
        m=values["operatorAll"]
        require(m<=q["m"] and (q["after"] is None or m>q["after"]),"active slice")
        gain=values["gains"]
        rank=len(q["locks"])
        require(gain[:rank]==q["locks"] and (q["threshold"] is None or gain[rank]>=q["threshold"])
                and (q["incumbent"] is None or gain>q["incumbent"]),"score predicate")
        return dict(witness=graph,values=values,fromCall=self.r["actualCalls"])

    def decide(self,kind,locks=(),threshold=None):
        self.time_check()
        r=self.r
        start=monotonic_ns()
        i=r["actualCalls"]+1
        path=self.folder/f"decision-{i}.als"
        q=dict(kind=kind,m=self.layout["slots"],step=self.layout["step"],locks=list(locks),
               threshold=threshold,after=self.prev["m"] if kind in ("EXTEND","DELTA") else None,
               incumbent=self.prev["gains"] if kind=="DELTA" else None)
        try:
            program=construct(self.p,self.a,self.layout["w"],self.time_check)
            program.request(q)
            c=program.c
            c.poll()
            if not self.levels:
                self.levels=program.levels
                require([x["priority"] for x in self.levels]==self.f["ranks"],"rank registration")
                save(self.folder/"goals.json",dict(levels=self.levels,terms=list(program.terms.values())))
            text=c.alloy()
            content=text.encode()
            path.write_bytes(content)
            dispatch=dict(call=i,event="START",query=q,model=path.relative_to(self.path).as_posix(),
                          modelHash=digest(content),circuit=digest(data(c.descriptor())),
                          layout=metrics(c,self.layout,len(content)))
        finally:
            compile_ns=monotonic_ns()-start
            r["compileNs"]+=compile_ns
        self.time_check()
        sent=self.elapsed()
        append(self.events,dispatch|dict(atNs=sent,compileNs=compile_ns))
        r["actualCalls"]=i
        try:
            answer=self.worker.execute(path,self.deadline,i)
            validate_return(answer)
            returned=self.elapsed()
            require(answer["translateNs"]+answer["solveNs"]<=returned-sent,"backend clock")
        except Exception as error:
            append(self.events,dict(call=i,event="FAILURE",atNs=self.elapsed(),error=str(error)))
            raise
        append(self.events,answer|dict(call=i,event="RETURN",atNs=returned))
        r["completedCalls"]+=1
        for key in ("translateNs","solveNs"): r[key]+=answer[key]
        self.time_check()
        start=monotonic_ns()
        try:
            candidate=None
            if answer["status"]=="SAT":
                candidate=self.check_sat(program,q,answer["assignment"],text)
        finally:
            cost=monotonic_ns()-start
            r["verifyNs"]+=cost
        checked=self.elapsed()
        if candidate and r["firstVerifiedNs"] is None: r["firstVerifiedNs"]=checked
        append(self.folder/"queries.jsonl",dict(query=q,status=answer["status"],call=i,candidate=candidate,
                                                  verifyNs=cost,checkedNs=checked))
        self.time_check()
        return candidate

    def lex(self,seed):
        # A positive difference is only an attainer. All LEVEL queries use the entire prefix.
        locks=[]
        ceiling=active_bounds.optimistic(self.f,active_bounds.floor(self.f))
        for i,row in enumerate(self.levels):
            hi=row["hi"]
            if ceiling[i] is not None: hi=min(hi,ceiling[i])
            lo=seed["values"]["gains"][i]
            require(lo<=hi,"unsound ceiling")
            while lo<hi:
                mid=(lo+hi+1)//2
                hit=self.decide("LEVEL",locks,mid)
                if hit is None:
                    hi=mid-1
                else:
                    seed=hit
                    lo=seed["values"]["gains"][i]
                    require(lo<=hi,"decision exceeds ceiling")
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
        raw,trace,self.p=frontend.load(request)
        (self.path/"request.json").write_bytes(raw)
        (self.path/"input.trace").write_bytes(trace)
        p=self.p
        self.r.update({k:p[k] for k in ("B","budget","sourceHash","requestHash")})
        self.a=domain.allocate(p)
        self.r.update(normalized=domain.normalize(p["traces"]),effectiveScope=self.a["effective"])
        bd=domain.bound(p,self.a)
        save(self.path/"bounds.json",dict(allocation=self.a,bounds=bd))
        self.f=active_bounds.derive(p,self.a,bd)
        save(self.path/"target.json",active_bounds.evidence(self.f))
        if self.f["impossible"]: return None,"CONFLICT"
        m=rectangles.start(self.f)
        best=self.prev=None
        while True:
            self.time_check()
            step=len(self.r["steps"])+1
            self.layout=rectangles.layout(p,self.a,step,m)
            self.folder=self.path/f"step-{step}-{m}"
            self.folder.mkdir()
            before=self.r["actualCalls"]
            self.levels=None
            seed=self.decide("FEASIBLE" if not self.prev else "DELTA" if best else "EXTEND")
            inherited=seed is None and best is not None
            cost=0
            if inherited:
                start=monotonic_ns()
                try: self.inherit(best)
                finally:
                    cost=monotonic_ns()-start
                    self.r["verifyNs"]+=cost
            elif seed:
                best=self.lex(seed)
            vector=best["values"]["gains"] if best else None
            residual=active_bounds.outside(self.f,m,vector)
            self.prev=dict(step=step,m=m,after=self.prev["m"] if self.prev else None,gains=vector,
                           fromCall=best["fromCall"] if best else None,calls=self.r["actualCalls"]-before,
                           inherited=inherited,inheritNs=cost,outside=active_bounds.evidence(residual))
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
        try: run.worker.close(run.deadline,abort=problem is not None)
        except Exception as error: problem=error
    elapsed=run.elapsed()
    if elapsed>=timeout_ms*10**6:
        problem=MissingDecision("TIMEOUT","total deadline including cleanup")
    state.update(elapsedNs=elapsed,objective=None,gains=None,directions=None,witness=None,diagnostic=None,
                 certificate=None,proofLevel=None,domain=None,uncovered=["unproved"])
    if problem is not None:
        if isinstance(problem,(MemoryError,OverflowError,RecursionError)): status="CAPACITY"
        elif isinstance(problem,(MissingDecision,frontend.Rejected)): status=problem.status
        elif isinstance(problem,(OSError,UnicodeError)) and "B" not in state: status="INVALID_INPUT"
        else: status="CHECK_FAILED"
        state.update(status=status,diagnostic=type(problem).__name__+" "+str(problem))
    else:
        state.update(status="OPTIMAL" if best else "UNSAT",domain="COMPLETE@final-scope",uncovered=[],
                     proofLevel="conditional-on-decisions",
                     certificate=dict(reason=reason,fromCall=best["fromCall"] if best else None))
        if best:
            state.update(witness=best["witness"])
            state.update({key:best["values"][key] for key in ("objective","directions","gains")})
    save(path/"result.json",state)
    save(path/"end.json",dict(elapsedNs=elapsed,closed=True,resultHash=digest((path/"result.json").read_bytes()),
                              eventsHash=digest(run.events.read_bytes())))
    return state
