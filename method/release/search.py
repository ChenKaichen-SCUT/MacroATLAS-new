"""Search and evidence protocol over a fixed complete graph instance (P10--P14)."""
from pathlib import Path
from hashlib import sha256
import json
import os
import time
import traceback

from . import frontend,rectangles,active_bounds
from .backends import Alloy, SMT, MissingDecision
from .blocks import analyze,catalog,regions
from .domain import scopes,allocate,bound,render,verify,tiny,normalize
from .encoding import construct,recover
from .frontend import UNARY,BINARY
from collections import Counter


PROTOCOL="release-r6.2"


def layout(p,a,engine,physical=None):
    """Closed-form counts. No rows, slots or model are allocated here."""
    n,B=p["n"],a["effective"] if physical is None else physical.w
    m=B-n
    series=(n+B-1)*m//2
    roles=int(bool(p["ops"]))+int(bool(set(p["ops"])&set(BINARY)))
    ports={"macro":roles*series,"atlas-b":2*series,"smt":2*m*(B-1),"tiny":0}[engine]
    return dict(scope=a["request"],effective=B,slots=m,portInputs=ports,matrixBytes=B*B*8)


def capacity(p,a,engine):
    z=layout(p,a,engine)
    limit=int(os.getenv("MACROATLAS_MATRIX_BYTES",str(32*1024**2)))
    ports=int(os.getenv("MACROATLAS_PORT_BITS","1000000"))
    if engine!="tiny" and (z["matrixBytes"]>limit or z["portInputs"]>ports):
        raise MissingDecision("CAPACITY",f"preflight {z}, limits bytes={limit}, ports={ports}")
    return z


def metrics(p,a,engine,b,plan,book,m,byte_count,physical=None):
    z=layout(p,a,engine,physical)
    if physical:
        z.update(w=physical.w,step=physical.step,layoutHash=physical.layoutHash,
                 estimatedPorts=physical.estimatedPorts,gates=len(m.c.defs)-2,
                 semanticB=a["effective"],temporalGates=m.c.temporal_count,
                 symbolicProfiles=m.c.profile_count)
    z.update(prefix=b,bytes=byte_count,inputs=len(m.c.inputs),width=None)
    if engine=="macro":
        by_length=Counter(len(w) for w in book["words"] if w)
        positions=sum(count*max(0,z["slots"]-d+1) for d,count in by_length.items())
        extra=len(book["exterior"])*z["slots"]
        keys=m.c.inputs.keys()
        actual=sum(k.startswith("block/") and k.split("/")[-1].split(",")[0] in UNARY for k in keys)
        if positions+extra!=actual or sum(k.startswith("port/") for k in keys)!=z["portInputs"]:
            raise ValueError("inconsistent layout")
        z.update(width=plan["width"],raw=book["raw"],first=book["globalCount"],
                 allEight=book["allEightCount"],remaining=book["sampleCount"],
                 perLength={str(d):by_length[d] for d in range(1,plan["width"]+1)},
                 representativeInputs=positions,exteriorInputs=extra,unaryInputs=actual,
                 internalIncidences=sum((d-1)*count*max(0,z["slots"]-d+1) for d,count in by_length.items()),
                 blockGuards=sum(k.endswith(("/packed","/private","/exterior")) for k,_ in m.c.facts),
                 temporalAssertions=sum(k.startswith("sample/") for k,_ in m.c.facts))
    return z


def dump(path,obj):
    data=(json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n").encode()
    path.write_bytes(data)
    return sha256(data).hexdigest()


def append(path,row):
    with path.open("ab",buffering=0) as f:
        f.write((json.dumps(row,ensure_ascii=False,sort_keys=True)+"\n").encode())
        os.fsync(f.fileno())


def digest(v):
    return sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def config(engine="macro",search="adaptive",semantics="atlas-release",scopePolicy="final-scope",
           b=None,firstQuotient=None,sampleQuotient=None,reuse=None,stopRule=None,smtSession=None,
           findAny=False,expected=False,stride=1,blockWidth="narrow",timeCircuit="classic",materialization=None):
    macro=engine=="macro"
    on="on" if macro else "off"
    return dict(engine=engine,semantics=semantics,scopePolicy=scopePolicy,search=search,b=b,
                firstQuotient=on if firstQuotient is None else firstQuotient,sampleQuotient=on if sampleQuotient is None else sampleQuotient,
                reuse=("both" if search=="guided" else "off") if reuse is None else reuse,
                stopRule=("enhanced" if search=="guided" else "classic") if stopRule is None else stopRule,
                smtSession="fresh" if smtSession is None else smtSession,findAny=findAny,expected=expected,stride=stride,
                blockWidth=blockWidth,timeCircuit=timeCircuit,
                **({} if materialization is None else dict(materialization=materialization)))


def validate(o):
    valid=frontend.require
    valid(type(o) is dict and o.keys() in (config().keys(),config(materialization="full").keys()),"configuration fields")
    if "materialization" in o:
        valid(o["engine"]=="macro" and o["materialization"] in ("full","progressive"),"Macro materialization")
    valid(type(o["expected"]) is bool and type(o["findAny"]) is bool,"operation")
    valid(o["blockWidth"] in ("narrow","enhanced","1","2","3","4") and
          o["timeCircuit"] in ("classic","profile") and
          (o["engine"]=="macro" or (o["blockWidth"],o["timeCircuit"])==("narrow","classic")),"block options")
    valid(o["engine"] in ("macro","atlas-b","smt","tiny"),"engine")
    valid(o["semantics"] in ("atlas-release","atlas-paper-cost"),"semantics")
    valid(o["search"] in ("full","adaptive","guided","fixed") and
          o["scopePolicy"] in ("first-sat","final-scope"),"strategy")
    valid((o["search"]=="fixed")== (o["b"] is not None) and
          (o["b"] is None or type(o["b"]) is int and o["b"]>=0),"fixed requires a prefix")
    valid(o["firstQuotient"] in ("off","on") and o["sampleQuotient"] in ("off","on") and
          (o["engine"]=="macro" or o["firstQuotient"]==o["sampleQuotient"]=="off"),"quotient")
    valid(o["reuse"] in ("off","catalog","delta","both") and o["stopRule"] in ("classic","enhanced"),"reuse")
    valid((o["engine"]=="macro" if o["search"]=="guided" else
           (o["reuse"]=="off" and o["stopRule"]=="classic" and o["stride"]==1))
          and type(o["stride"]) is int and o["stride"]>=1,"guided options")
    valid(o["smtSession"]=="fresh" or o["smtSession"]=="incremental" and o["engine"]=="smt","SMT session")


def validate_return(raw, model, options):
    """Reject ill-formed transport data before RETURN or any exclusion."""
    if type(raw) is not dict:
        raise ValueError("decision frame")
    status=raw.get("status")
    if status in ("UNKNOWN","TIMEOUT"):
        raise MissingDecision(status,"undecided backend")
    if (raw.keys()!={"status","assignment","translateNs","solveNs","session","frames"} or
            status not in ("SAT","UNSAT") or
            any(type(raw[k]) is not int or raw[k]<0 for k in ("translateNs","solveNs"))):
        raise ValueError("decision schema")
    smt=options["engine"]=="smt"
    if (raw["session"]!=(options["smtSession"] if smt else "fresh") or
            raw["frames"]!=([0,1,0] if smt else [0,0]) or
            any(type(x) is not int for x in raw["frames"])):
        raise ValueError("decision session")
    ids=raw["assignment"]
    if (type(ids) is not list or any(type(i) is not int or not 2<=i<len(model.c.defs) for i in ids)
            or ids!=sorted(set(ids)) or (status=="UNSAT" and ids)
            or (smt and not set(ids)<=set(model.c.inputs.values()))):
        raise ValueError("decision assignment")


def optimism(levels,terms,b,limits,enhanced):
    result=[]
    for row in levels:
        total=row["hi"]
        for item in terms:
            if item["priority"]!=row["priority"] or item["origin"]!=["default"]:
                continue
            leaf=limits["L"] if enhanced else 1
            unary=limits["U"] if enhanced else 0
            total-=max(leaf+unary+b,int(limits["needEdge"]))
        result.append(total)
    return result


class Run:
    def __init__(self,folder,opts,deadline,worker):
        self.out,self.o,self.deadline,self.worker=folder,opts,deadline,worker
        self.engine,self.mode=opts["engine"],opts["semantics"]
        self.default=not opts["findAny"]
        self.completed=self.calls=self.controls=self.round_start=0
        self.rounds=[]
        self.records=[]
        self.counters={z:0 for z in ("compileNs","translateNs","solveNs","verifyNs")}
        self.pending=None
        self.active="materialization" in opts
        self.protocol=rectangles.VERSION if self.active else PROTOCOL
        self.limits=rectangles.limits() if self.active else None
        self.physical=self.attempt=None

    def time_check(self):
        if time.monotonic()>=self.deadline:
            raise MissingDecision("TIMEOUT","end-to-end deadline")

    def event(self,kind,**data):
        append(self.out/"events.jsonl",dict(protocol=self.protocol,event=kind,call=self.calls+int(kind=="START"),atNs=time.monotonic_ns(),
                                          request=self.a["request"],engine=self.engine,**data))

    def decide(self,kind,locks=(),threshold=None,after=None,incumbent=None):
        self.time_check()
        q=dict(kind=kind,b=self.b,locks=list(locks),threshold=threshold,after=after,incumbent=incumbent)
        if self.active:
            q.update(m=self.physical.m,step=self.physical.step)
        t=time.monotonic_ns()
        p,a,o=self.p,self.a,self.o
        m=None
        book=None
        reused=False
        file=None
        folder=self.current
        if self.engine=="macro":
            if self.cached is not None:
                if self.cached[0]!=self.plan["keyHash"]:
                    raise ValueError("contaminated catalog")
                book=self.cached[1]
                reused=True
            else:
                book=catalog(p,self.plan)
                if o["reuse"] in ("both","catalog"):
                    self.cached=self.plan["keyHash"],book
            if not (self.sd/"representative-proof.json").exists():
                dump(self.sd/"representative-proof.json",book)
        if self.engine!="tiny":
            self.time_check()
            limit=self.limits["GATE_LIMIT"] if self.active else int(os.getenv("MACROATLAS_GATE_LIMIT","2000000"))
            m=construct(p,a,o,self.plan,book,self.time_check,limit,
                        physical=self.physical.w if self.active else None)
            m.request(q)
            m.c.poll()
            self.time_check()
            if self.levels is None:
                self.levels=m.levels
                self.terms=list(m.terms.values())
                if self.active:
                    for key in ("origin","priority","kind","direction"):
                        if [r[key] for r in self.terms]!=[r[key] for r in self.target["terms"]]:
                            raise ValueError("source objective mismatch")
                dump((folder if self.active else self.sd)/"goals.json",dict(levels=self.levels,terms=self.terms))
            elif self.levels!=m.levels or self.terms!=list(m.terms.values()):
                raise ValueError("changed goals")
            ext="smt2" if self.engine=="smt" else "als"
            file=folder/f"decision-{self.calls+1}.{ext}"
            text=m.c.smt() if ext=="smt2" else m.c.alloy()
            file.write_bytes(text.encode())
        report=metrics(p,a,self.engine,self.b,self.plan,book,m,len(text.encode()),self.physical) if m else None
        duration=time.monotonic_ns()-t
        self.counters["compileNs"]+=duration
        self.time_check()
        start=dict(protocol=self.protocol,layout=report,call=self.calls+1,query=q,model=file.relative_to(self.out).as_posix() if file else None,
                   modelHash=sha256(text.encode()).hexdigest() if file else None,catalogHit=reused,
                   compileNs=duration,circuit=digest(m.c.descriptor()) if m else None)
        self.event("START",**{k:v for k,v in start.items() if k not in ("call","protocol")})
        self.calls+=1
        self.pending=start
        witness=None
        projection=None
        info=None
        selected=[]
        if self.engine=="tiny":
            t=time.monotonic_ns()
            count,pool=tiny(p,a,self.mode,self.default,self.b,self.deadline)
            if pool:
                witness,projection=max(pool,key=lambda x:x[1]["gains"])
            raw=dict(status="SAT" if pool else "UNSAT",translateNs=0,solveNs=time.monotonic_ns()-t,
                     enumerated=count,feasible=len(pool))
        else:
            sent=time.monotonic_ns()
            raw=self.backend.execute(file,self.deadline)
            duration=time.monotonic_ns()-sent
            validate_return(raw,m,o)
            if raw["translateNs"]+raw["solveNs"]>duration:
                raise ValueError("backend duration")
        self.event("RETURN",**raw)
        self.counters["translateNs"]+=raw["translateNs"]
        self.counters["solveNs"]+=raw["solveNs"]
        self.completed+=1
        self.pending=None
        self.time_check()
        t=time.monotonic_ns()
        if raw["status"]=="SAT":
            if m:
                selected=set(raw["assignment"])&set(m.c.inputs.values())
                witness,projection=recover(m,a,selected)
                if self.engine!="smt":
                    bits=m.c.evaluate(selected)
                    declared={int(x[1:]) for x in text.split("{")[1].partition("}")[0].partition(":")[0].replace(","," ").split()}
                    if {i for i in declared if bits(i)}!=set(raw["assignment"]):
                        raise ValueError("Alloy definitions do not match assignment")
            values=verify(p,a,witness,self.mode,self.default,checkpoint=self.time_check)
            if any(values[k]!=v for k,v in projection.items()):
                raise ValueError("projection disagreement")
            scores=values["gains"]
            if self.active:
                used=values["operatorAll"]
                if used>self.physical.m or (after is not None and used<=after[0] and values["binaryReach"]<=after[1]):
                    raise ValueError("rectangle membership")
                if incumbent is not None and scores<=incumbent:
                    raise ValueError("strict improvement")
            if (values["binaryReach"]>self.b or scores[:len(locks)]!=list(locks) or
                threshold is not None and scores[len(locks)]<threshold or
                not self.active and after is not None and (values["binaryReach"]<=after or scores<=incumbent)):
                raise ValueError("decision mismatch")
            if self.engine=="macro":
                info=regions(witness,values,[k for k,b in m.c.inputs.items() if b in selected],self.plan,book)
            candidate=dict(witness=witness,values=values,fromCall=self.calls,regions=info)
        elif raw["status"]=="UNSAT":
            candidate=None
        else:
            raise MissingDecision("UNKNOWN",raw["status"])
        self.time_check()
        elapsed=time.monotonic_ns()-t
        self.counters["verifyNs"]+=elapsed
        record=dict(**start,**raw,verifyNs=elapsed,candidate=candidate)
        append(folder/"queries.jsonl",record)
        return candidate

    def lex(self,prior):
        if self.engine=="tiny":
            return self.decide("ENUMERATE"),"ENUMERATE",[]
        if prior and prior["candidate"] and self.o["reuse"] in ("both","delta"):
            prior_gains=prior["candidate"]["values"]["gains"]
            after=[prior["m"],prior["b"]] if self.active else prior["b"]
            winner=self.decide("DELTA",after=after,incumbent=prior_gains)
            if not winner:
                if self.active:
                    point=verify(self.p,self.a,prior["candidate"]["witness"],self.mode,self.default,checkpoint=self.time_check)
                    if (point!=prior["candidate"]["values"] or point["operatorAll"]>self.physical.m
                            or point["binaryReach"]>self.b):
                        raise ValueError("invalid inheritance")
                    self.time_check()
                return prior["candidate"],"INHERIT",[]
            how="IMPROVE"
        elif self.active and prior and self.o["reuse"] in ("both","delta"):
            winner=self.decide("EXTEND",after=[prior["m"],prior["b"]])
            how="EXTEND"
        else:
            winner=self.decide("FEASIBLE")
            how="FRESH"
        if not winner: return None,how,[]
        locked=[]
        for j,row in enumerate(self.levels):
            lower=winner["values"]["gains"][j]
            upper=row["hi"]
            if self.active:
                f=self.target
                hi=active_bounds.optimistic(f,active_bounds.floor(f))[j]
                if hi is not None: upper=min(upper,hi)
            if not row["lo"]<=lower<=upper:
                raise ValueError("unsound score interval")
            while lower<upper:
                target=(lower+upper+1)//2
                better=self.decide("LEVEL",locked,target)
                if better:
                    winner=better
                    lower=better["values"]["gains"][j]
                    if lower>upper: raise ValueError("failed exclusion")
                else:
                    upper=target-1
            locked.append(lower)
        return winner,how,locked

    def fixed_scope(self,s):
        if self.active:
            return self.rectangles(s)
        self.a=a=allocate(self.p,s)
        o,p=self.o,self.p
        capacity(p,a,self.engine)
        self.time_check()
        self.sd=self.out/f"scope-{s}"
        self.sd.mkdir()
        self.levels=self.terms=self.plan=self.cached=None
        self.backend=self.worker if self.engine!="smt" else SMT(o["smtSession"]=="incremental")
        bd=bound(p,a,self.mode,self.default)
        if self.engine=="macro":
            self.plan=analyze(p,a,o)
            dump(self.sd/"observation-plan.json",self.plan)
        dump(self.sd/"bounds.json",dict(allocation=a,bounds=bd))
        strategy=o["search"]
        record=dict(request=s,effectiveScope=a["effective"],firstCall=self.calls+1,rounds=[],
                    width=self.plan["width"] if self.plan else None)
        self.records.append(record)
        if strategy=="guided" and bd["conflict"]:
            record.update(status="UNSAT",certificate="STATIC_UNSAT",lastCall=self.calls)
            return None
        high=bd["high"] if strategy=="guided" else bd["ceiling"]
        low=bd["low"] if strategy=="guided" else 0
        if strategy=="fixed": low=high=min(o["b"],bd["ceiling"])
        if strategy=="full": low=high
        previous=None
        winner=None
        self.b=low
        try:
            while True:
                self.time_check()
                start=time.monotonic_ns()
                before=self.round_start=self.calls
                spent=self.counters.copy()
                self.current=self.sd/f"round-{self.b}"
                self.current.mkdir()
                winner,how,locked=self.lex(previous)
                upper=None
                if strategy=="fixed": certificate="FIXED"
                elif self.b==high: certificate="EXHAUSTED"
                else:
                    certificate="CONTINUE"
                    if winner and self.engine!="tiny":
                        upper=optimism(self.levels,self.terms,self.b,bd,o["stopRule"]=="enhanced")
                        if winner["values"]["gains"]>=upper:
                            certificate="BOUND"
                previous=dict(request=s,b=self.b,candidate=winner,locked=locked,method=how,
                              actualCalls=self.calls-before,firstCall=before+1,lastCall=self.calls,
                              certificate=certificate,optimistic=upper,elapsedNs=time.monotonic_ns()-start,
                              **{k:v-spent[k] for k,v in self.counters.items()})
                record["rounds"].append(previous)
                self.rounds.append(previous)
                dump(self.current/"result.json",previous)
                if certificate!="CONTINUE": break
                self.b=min(self.b+o["stride"],high)
            record.update(lastCall=self.calls,certificate=certificate,status="SAT" if winner else "UNSAT")
            return winner
        finally:
            if self.engine=="smt": self.backend.close()

    def rectangles(self,s):
        o,p=self.o,self.p
        self.round_start=self.calls
        self.a=a=allocate(p,s)
        bd=bound(p,a,self.mode,self.default)
        self.target=f=active_bounds.derive(p,a,bd,o)
        label=str(s) if len(str(s))<=128 else f"large-{len(self.records)+1}"
        self.sd=self.out/f"scope-{label}"
        self.sd.mkdir()
        self.backend=self.worker
        self.cached=None
        self.plan=analyze(p,a,o)
        dump(self.sd/"observation-plan.json",self.plan)
        dump(self.sd/"bounds.json",dict(allocation=a,bounds=bd))
        dump(self.sd/"target.json",active_bounds.evidence(f))
        report=dict(request=s,effectiveScope=a["effective"],firstCall=self.calls+1,
                    width=self.plan["width"],rounds=[])
        self.records.append(report)
        if f["impossible"]:
            report.update(status="UNSAT",certificate="STATIC_UNSAT",lastCall=self.calls)
            return None
        m,b=rectangles.start(f,o)
        previous=None
        while True:
            start=time.monotonic_ns()
            before=self.round_start=self.calls
            spent=self.counters.copy()
            step=len(report["rounds"])+1
            self.b=b
            self.physical=rectangles.Layout.create(p,a,self.plan,step,m,b)
            self.attempt=dict(scope=s,preflight=self.physical.report(),previous=step-1 or None)
            self.time_check()
            self.physical.check(self.limits)
            suffix=str(b) if len(str(b))<=128 else "large"
            self.current=self.sd/f"step-{step}-{m}-{suffix}"
            self.current.mkdir()
            # Scope-invariant directory, fresh circuit and comparison offsets.
            self.levels=self.terms=None
            winner,how,locked=self.lex(previous)
            gains=winner["values"]["gains"] if winner else None
            proof=active_bounds.outside(f,m,b,gains,o["stopRule"]=="enhanced")
            reasons=[proof[side]["reason"] for side in ("X","Y")]
            done="OPEN" not in reasons
            mark=("BOUND" if "BOUND" in reasons else "EXHAUSTED") if done else "CONTINUE"
            previous=dict(request=s,step=step,m=m,b=b,prev=step-1 or None,
                          preflight=self.physical.report(),outside=active_bounds.evidence(proof),
                          candidate=winner,method=how,locked=locked,optimistic=None,
                          actualCalls=self.calls-before,firstCall=before+1,lastCall=self.calls,
                          certificate=mark,elapsedNs=time.monotonic_ns()-start,
                          **{k:v-spent[k] for k,v in self.counters.items()})
            report["rounds"].append(previous)
            dump(self.current/"result.json",previous)
            self.time_check()
            if done:
                report.update(lastCall=self.calls,certificate=mark,status="SAT" if winner else "UNSAT")
                return winner
            m,b=rectangles.advance(f,o,m,b,proof)


    def execute(self,p,data):
        self.p=p
        winner=None
        scopes_to_try=scopes(p,self.o["scopePolicy"])
        for s in scopes_to_try:
            winner=self.fixed_scope(s)
            if winner: break
        self.time_check()
        chosen=self.records[-1]
        result=dict(status="UNSAT",objective=None,witness=None,certificate=chosen["certificate"],
                    proofLevel="pending-independent-check",scopeSequence=[r["request"] for r in self.records],
                    effectiveScope=chosen["effectiveScope"],b=chosen["rounds"][-1]["b"] if chosen["rounds"] else None,
                    domain=("PREFIX" if self.o["search"]=="fixed" else "COMPLETE")+"@"+self.o["scopePolicy"])
        if self.active:
            result.update(m=chosen["rounds"][-1]["m"] if chosen["rounds"] else None,uncovered=[])
        if winner:
            result.update(**winner,formula=render(winner["witness"]),**winner["values"])
            result["status"]="OPTIMAL" if result["objective"] else "SAT"
            if self.engine=="macro":
                dump(self.out/"explicit-regions.json",winner["regions"])
        if self.o["expected"]:
            # A separate deterministic enumeration. No expected text enters decisions.
            fields=data.decode().split("---",5)
            targets={s.strip() for s in (fields[4] if len(fields)>4 else "").split(";") if s.strip()}
            attempt=dict(status="EXHAUSTED",results=[])
            result["expectation"]=attempt
            for s in scopes(p,self.o["scopePolicy"]):
                self.time_check()
                a=allocate(p,s)
                cap=self.o["b"] if self.o["search"]=="fixed" else a["effective"]
                ret=dict(request=s,b=cap)
                append(self.out/"enumeration.jsonl",dict(ret,event="START",protocol=self.protocol))
                self.controls+=1
                count,pool=tiny(p,a,self.mode,self.default,cap,self.deadline)
                best=max((z["gains"] for _,z in pool),default=None)
                found=next((g for g,z in pool if z["gains"]==best and render(g) in targets),None)
                ret.update(visited=count,gains=best,match=found)
                append(self.out/"enumeration.jsonl",dict(ret,event="RETURN",protocol=self.protocol))
                attempt["results"].append(ret)
                if found:
                    attempt["status"]="HIT"
                    break
        self.time_check()
        return result


def solve(request,out,options,timeout_ms=120000,worker=None):
    request,out=Path(request),Path(out)
    start=time.monotonic_ns()
    out.mkdir(parents=True,exist_ok=not (isinstance(options,dict) and "materialization" in options))
    if any(out.iterdir()): raise FileExistsError(out)
    # Valid configurations contain only scalar values. Keep a private copy.
    try:
        validate(options)
        frontend.require(type(timeout_ms) is int and timeout_ms>0,"timeout")
    except frontend.Rejected as exc:
        command=dict(protocol=PROTOCOL,options=options,timeoutMs=timeout_ms,caseId=request.stem)
        record=dict(**command,status=exc.status,diagnostic=str(exc),actualCalls=0,
                    completedCalls=0,controlCalls=0,lastRoundCalls=0,scopes=[],fallback=False,
                    witness=None,objective=None,certificate=None,proofLevel="none",
                    elapsedNs=time.monotonic_ns()-start,translateNs=0,solveNs=0,compileNs=0,verifyNs=0)
        dump(out/"command.json",command)
        dump(out/"result.json",record)
        return record
    options=options.copy()
    own=worker is None
    if own: worker=Alloy(out/"alloy.log")
    committed=None
    interrupted=None
    dispose=own
    deadline=start/1e9+min(timeout_ms,2**53)/1000
    run=Run(out,options,deadline,worker)
    engine=options["engine"]
    model="macro-profile-v2" if options["timeCircuit"]=="profile" else "classic-v2"
    record=dict(protocol=run.protocol,modelVersion=model,caseId=request.stem,options=options,semantics=options["semantics"],
                scopePolicy=options["scopePolicy"],engine=engine,search=options["search"],
                backend={"smt":"Z3","tiny":"ordered-enumeration"}.get(engine,"AlloyMax-1.0.3/SAT4J"),
                representation={"smt":"adjacency","tiny":"ordered","atlas-b":"explicit","macro":"blocks"}[engine],
                fallback=False,timeoutMs=timeout_ms)
    if run.active: record["limits"]=run.limits
    dump(out/"command.json",record)
    try:
        try:
            if timeout_ms>2**53: raise OverflowError("timeout capacity")
            if request.suffix==".trace":
                data=request.read_bytes()
                (out/"input.trace").write_bytes(data)
                raw=json.dumps(dict(schema=1,trace=request.name,B=frontend.split(data)["B"])).encode()
            else:
                raw=request.read_bytes()
                (out/"request.json").write_bytes(raw)
                doc=frontend.envelope_object(raw)
                data=(request.parent/doc["trace"]).read_bytes()
            (out/"request.json").write_bytes(raw)
            (out/"input.trace").write_bytes(data)
            p=frontend.compile_bytes(raw,data)
        except frontend.Rejected:
            raise
        except (ValueError,TypeError,KeyError,UnicodeError) as exc:
            raise frontend.Rejected(str(exc)) from exc
        record.update(sourceHash=p["sourceHash"],requestHash=p["requestHash"],budget=p["budget"],B=p["B"],
                      alphabet=p["ops"],normalization="primitive-rotate-1")
        dump(out/"source.json",p)
        dump(out/"sample.json",normalize(p["traces"]))
        outcome=run.execute(p,data)
        if own:
            dispose=False
            worker.close()
        if run.active:
            run.time_check()
            elapsed=time.monotonic_ns()-start
            if elapsed>=timeout_ms*1_000_000:
                raise MissingDecision("TIMEOUT","completion deadline")
            committed=elapsed
        record.update(outcome)
    except BaseException as err:
        if isinstance(err,(KeyboardInterrupt,SystemExit)): interrupted=err
        if isinstance(err,(OverflowError,MemoryError,RecursionError)): status="CAPACITY"
        elif isinstance(err,TimeoutError): status="TIMEOUT"
        elif isinstance(err,frontend.Rejected) and run.calls==0: status=err.status
        elif isinstance(err,MissingDecision):
            status=err.status if err.status in ("CAPACITY","TIMEOUT","UNKNOWN","BACKEND_ERROR","INVALID_MODEL") else "BACKEND_ERROR"
        else: status="INVALID_MODEL" if isinstance(err,ValueError) else "BACKEND_ERROR"
        diagnostic=str(err) or type(err).__name__
        if dispose or (not own and run.pending and engine in ("atlas-b","macro")
                       and callable(getattr(worker,"close",None))):
            try: worker.close()
            except Exception as cleanup:
                diagnostic+=f" (cleanup failed: {cleanup})"
        record.update(status=status,diagnostic=diagnostic,witness=None,objective=None,
                      certificate=None,proofLevel="none")
        if run.active and status not in ("INVALID_INPUT","UNSUPPORTED"):
            record["attempt"]=run.attempt
        if run.pending:
            run.event("FAILURE",status=status,diagnostic=diagnostic)
        if status not in ("INVALID_INPUT","UNSUPPORTED"):
            (out/"failure.txt").write_text(traceback.format_exc())
    record.update(actualCalls=run.calls,completedCalls=run.completed,controlCalls=run.controls,
                  lastRoundCalls=run.calls-run.round_start,
                  scopes=run.records,elapsedNs=committed if committed is not None else time.monotonic_ns()-start,
                  **run.counters)
    dump(out/"result.json",record)
    if interrupted is not None: raise interrupted
    return record
