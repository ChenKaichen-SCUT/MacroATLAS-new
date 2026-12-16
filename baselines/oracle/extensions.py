"""Independent bounded SMT solver and proof log for the v1 rooted-domain extension."""
import json
from dataclasses import asdict
from pathlib import Path
import sys
import time
import traceback
import z3
from extension_spec import FULL, Spec, Unsupported
from extension_encoding import Encoding, total
from extension_verify import verify


def save(path, data):
    path.write_text(json.dumps(data,indent=2)+"\n", encoding="utf8")


class Incomplete(Exception):
    def __init__(self, status, message):
        self.status = status
        super().__init__(message)


def remaining(deadline):
    ms = int((deadline-time.monotonic())*1000)
    if ms < 1:
        raise Incomplete("TIMEOUT","total SMT deadline")
    return min(ms,2147483647)


def append(path, event):
    with path.open("a", encoding="utf8") as f:
        print(json.dumps(event), file=f)


class Session:
    """Request-local ownership. One permanent encoding per size in incremental mode."""
    def __init__(self, mode="fresh", hook=lambda stage: None):
        if mode not in ("fresh","incremental"):
            raise ValueError("invalid SMT session")
        self.mode, self.hook = mode, hook
        self.cache, self.history, self.instances = {}, [], 0
        self.calls = self.pushes = self.pops = self.hits = 0
        self.owner = None

    def stats(self):
        return dict(mode=self.mode,pushes=self.pushes,pops=self.pops,crossRoundHits=self.hits,
                    instances=self.instances,sessions=self.history)

    def push(self, solver):
        solver.push()
        self.pushes += 1

    def pop(self, solver):
        solver.pop()
        self.pops += 1

    def acquire(self, run, n):
        if self.owner is None:
            self.owner = run.p
        if self.owner is not run.p:
            raise ValueError("foreign request")
        if n in self.cache:
            enc = self.cache[n]
            self.hits += 1
        else:
            enc = Encoding(run.p,run.p.hi if self.mode=="incremental" else run.k,n)
            self.instances+=1
            enc.session_id = self.instances
            if self.mode=="incremental":
                self.cache[n]=enc
        self.history.append(dict(id=enc.session_id,n=n,b=run.k))
        run.models[n]=enc
        if self.mode=="incremental":
            self.push(enc.solver)
            run.frames.append(enc.solver)
            enc.solver.add(total(enc.is_binary(i) for i in range(n)) <= run.k)
        return enc


class Fixed:
    def __init__(self, spec, k, folder, deadline, session=None):
        self.p, self.k, self.dir, self.deadline = spec, k, folder, deadline
        self.session = session or Session()
        self.calls, self.models, self.locks, self.frames = 0, {}, [], []
        self.solver_ns = self.verify_ns = 0
        folder.mkdir()

    def check(self, e, n, i, threshold):
        s, solver = self.session, e.solver
        name = f"query-{self.calls}.smt2"
        row = dict(size=n,b=self.k,locks=list(self.locks),level=i,threshold=threshold,model=name,
                   callId=s.calls+1,sessionId=e.session_id,kind="CHECK",status="ERROR")
        (self.dir/name).write_text(solver.to_smt2())
        s.hook("before_dispatch")
        solver.set(timeout=remaining(self.deadline))
        append(self.dir/"events.jsonl",dict(row,event="START"))
        self.calls += 1
        s.calls += 1
        try:
            begin=time.monotonic_ns()
            try:
                answer=solver.check()
            finally:
                self.solver_ns += time.monotonic_ns()-begin
            row["backendStatus"]=str(answer).upper()
            append(self.dir/"events.jsonl",dict(row,event="RETURN"))
            if answer==z3.unknown:
                reason=solver.reason_unknown()
                raise Incomplete("TIMEOUT" if "timeout" in reason else "UNKNOWN",reason)
            if answer==z3.sat:
                begin=time.monotonic_ns()
                try:
                    s.hook("before_decode")
                    w=e.result(solver.model())
                    if (not verify(self.p,self.k,w) or w["objective"][:len(self.locks)]!=self.locks or
                            i is not None and (w["objective"][i]<threshold if self.p.goals[i].maximum
                                               else w["objective"][i]>threshold)):
                        raise Incomplete("VERIFICATION_FAILED","SMT witness violates task or probe")
                    row.update(witness=w,objective=w["objective"])
                except Incomplete:
                    raise
                except Exception as exc:
                    raise Incomplete("VERIFICATION_FAILED",f"SMT decode: {exc}") from exc
                finally:
                    self.verify_ns+=time.monotonic_ns()-begin
            row["status"]=row["backendStatus"]
            return row.get("witness")
        except Exception as exc:
            row.update(status=getattr(exc,"status","ERROR"),diagnostic=str(exc))
            raise
        finally:
            append(self.dir/"queries.jsonl",row)

    def probe(self, i=None, threshold=None):
        """A negative probe requires all exact sizes to be excluded."""
        for n in range(1,self.p.B+1):
            remaining(self.deadline)
            e=self.models.get(n) or self.session.acquire(self,n)
            solver=e.solver
            self.session.push(solver)
            try:
                for j,opt in enumerate(self.locks):
                    solver.add(e.scores[j]==opt)
                if i is not None:
                    solver.add(e.scores[i]>=threshold if self.p.goals[i].maximum else e.scores[i]<=threshold)
                w=self.check(e,n,i,threshold)
                if w is not None:
                    return w
            finally:
                try:
                    self.session.hook("before_pop")
                finally:
                    self.session.pop(solver)
        return None

    def solve(self):
        try:
            return self.optimize()
        finally:
            while self.frames:
                self.session.pop(self.frames.pop())

    def optimize(self):
        best = self.probe()
        if best is None:
            return dict(status="UNSAT",dag=None,objective=None,bindings={},verified=False)
        proof = []
        for i,g in enumerate(self.p.goals):
            lower, upper = int(g.kind=="min-size"), g.upper(self.p.B)
            lo, hi = lower, upper
            excluded = set()
            while lo < hi:
                mid = (lo+hi+int(g.maximum))//2
                w = self.probe(i,mid)
                if w is None:
                    excluded.add(mid)
                    if g.maximum:
                        hi=mid-1
                    else:
                        lo=mid+1
                else:
                    best = w
                    if g.maximum:
                        lo=w["objective"][i]
                    else:
                        hi=w["objective"][i]
            extreme = lo==(upper if g.maximum else lower)
            if best["objective"][i]!=lo or not extreme and lo+(1 if g.maximum else -1) not in excluded:
                raise Incomplete("ERROR","missing proof of optimality")
            proof.append(dict(goal=asdict(g),level=i,direction="MAX" if g.maximum else "MIN",
                              previous=self.locks.copy(),locked=lo,range=[lower,upper],
                              exclusion="RANGE" if extreme else "UNSAT_ALL_SIZES"))
            self.session.hook("before_lock")
            self.locks.append(lo)
        begin=time.monotonic_ns()
        try:
            valid=best["objective"]==self.locks and verify(self.p,self.k,best)
        finally:
            self.verify_ns+=time.monotonic_ns()-begin
        if not valid:
            raise Incomplete("VERIFICATION_FAILED","invalid final vector")
        return dict(best,status="OPTIMAL",levels=proof,verified=True)


def solve(spec, mode, b, output, deadline, session=None):
    session=session or Session()
    started=time.monotonic()
    if mode not in ("adaptive","full","fixed") or (mode=="fixed") != (b is not None) or b is not None and b<0:
        raise ValueError("conflicting b and search")
    save(output/"analysis.json",dict(backend="Z3",B=spec.B,hard=spec.hard,optional=spec.optional,
         syntax=spec.syntax,origins=spec.origins,declarations=spec.declarations,
         derivations=spec.derivations,operators=sorted(FULL[o] for o in spec.task.operators),AP=sorted(spec.aps,key=lambda v:int(v[1:])),rules=spec.rules,objectives=[asdict(g) for g in spec.goals]))
    limits = range(spec.hi+1) if mode=="adaptive" else [spec.hi if mode=="full" else min(b,spec.hi)]
    rounds = []
    last = None
    for k in limits:
        start = time.monotonic()
        run = Fixed(spec,k,output/f"round-{k}",deadline,session)
        certificate = None
        try:
            record = run.solve()
            remaining(deadline)
            vector = record["objective"]
            if last is not None:
                def key(vec):
                    return [(-x if g.maximum else x) for x,g in zip(vec,spec.goals)]
                if vector is None or key(vector)>key(last):
                    raise Incomplete("ERROR",f"nonmonotone at b={k}: {last} -> {vector}")
            last = vector
            certificate = "CONTINUE"
            if mode=="fixed":
                certificate = "FIXED"
            elif k==spec.hi:
                certificate = "EXHAUSTED"
            elif vector and vector[-1]<=k+2 and all(x==(g.upper(spec.B) if g.maximum else 0)
                   for x,g in zip(vector[:-1],spec.goals[:-1])):
                certificate = "SIZE_BOUND" if len(vector)==1 else "PREFIX_BOUND"
        except Exception as exc:
            traceback.print_exc()
            vector=None
            record=dict(status=getattr(exc,"status","ERROR"),objective=None,dag=None,verified=False,
                        diagnostic=str(exc),bindings={})
        elapsed=int((time.monotonic()-start)*1000)
        solver,verify_ms = run.solver_ns//1000000, run.verify_ns//1000000
        summary = dict(B=spec.B,b=k,objective=vector,certificate=certificate,status=record["status"],
                       backend="Z3-"+z3.get_version_string(),costScope=spec.B,slotCount=spec.B,
                       elapsedMs=elapsed,solverMs=solver,verifyMs=verify_ms,compileMs=elapsed-solver-verify_ms,
                       solverCalls=run.calls,callUnit="Z3_CHECK",
                       evidence=f"round-{k}/result.json")
        rounds.append(summary)
        record.update(summary)
        save(run.dir/"result.json",record)
        if certificate!="CONTINUE":
            record.update(rounds=rounds,requestedBinaries=b,domain="FIXED" if b is not None else "FULL_B",
                          sessionStats=session.stats(),metricsVersion=2,metricsComplete=True,
                          totalMs=int((time.monotonic()-started)*1000),lastRoundElapsedMs=elapsed,
                          lastRoundSolverCalls=run.calls,totalSolverCalls=session.calls,
                          sumRoundElapsedMs=sum(r["elapsedMs"] for r in rounds))
            for key in ("elapsedMs","solverCalls","solverMs","compileMs","verifyMs"):
                record[key]=sum(r[key] for r in rounds)
            return record
    raise RuntimeError("empty domain")


def main(request,engine,mode,raw_b,quotient,ms,out,session_mode="fresh"):
    output = Path(out)
    deadline = time.monotonic()+int(ms)/1000
    parsing = True
    try:
        spec = Spec(Path(request))
        parsing = False
        result = solve(spec,mode,None if raw_b=="-" else int(raw_b),output,deadline,Session(session_mode))
    except Unsupported as exc:
        result = dict(status="UNSUPPORTED",diagnostic=str(exc))
    except Incomplete as exc:
        result = dict(status=exc.status,diagnostic=str(exc))
    except Exception as exc:
        traceback.print_exc()
        result = dict(status="INVALID_INPUT" if parsing and isinstance(exc,ValueError) else "ERROR",
                      diagnostic=str(exc))
    save(output/"engine.json",result)
    return 0 if result["status"] in {"OPTIMAL","UNSAT","INVALID_INPUT","UNSUPPORTED"} else 1


if __name__ == "__main__":
    if any(k.split("=")[0]=="--semantics" for k in sys.argv[1:]):
        import subprocess
        if "--engine" in sys.argv and sys.argv[sys.argv.index("--engine")+1]!="smt":
            raise SystemExit("the oracle entry only accepts smt")
        sys.exit(subprocess.call([sys.executable,"-B",str(Path(__file__).resolve().parents[2]/"scripts/solve_extensions.py"),
                                  *sys.argv[1:],"--engine","smt"]))
    sys.exit(main(*sys.argv[1:]))
