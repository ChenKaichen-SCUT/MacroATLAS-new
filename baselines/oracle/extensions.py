"""Independent bounded SMT solver and proof log for the v1 rooted-domain extension."""
import json
from dataclasses import asdict
from pathlib import Path
import sys
import time
import traceback
import z3
from extension_spec import Spec, Unsupported
from extension_encoding import Encoding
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


class Fixed:
    def __init__(self, spec, k, folder, deadline):
        self.p, self.k, self.dir, self.deadline = spec, k, folder, deadline
        self.calls, self.models, self.locks = 0, {}, []
        folder.mkdir()

    def probe(self, i=None, threshold=None):
        """Disjunction across *all* exact sizes. A negative reply needs every size excluded."""
        for n in range(1,self.p.B+1):
            remaining(self.deadline)
            if n not in self.models:
                self.models[n] = Encoding(self.p,self.k,n)
            e = self.models[n]
            solver = e.solver
            solver.push()
            try:
                for j,opt in enumerate(self.locks):
                    solver.add(e.scores[j]==opt)
                if i is not None:
                    solver.add(e.scores[i]>=threshold if self.p.goals[i].maximum else e.scores[i]<=threshold)
                name = f"query-{self.calls}.smt2"
                (self.dir/name).write_text(solver.to_smt2())
                solver.set(timeout=remaining(self.deadline))
                answer = solver.check()
                self.calls += 1
                evidence = dict(size=n,locks=self.locks,level=i,threshold=threshold,model=name,status=str(answer).upper())
                if answer==z3.sat:
                    evidence["witness"] = e.result(solver.model())
                with (self.dir/"queries.jsonl").open("a") as log:
                    print(json.dumps(evidence),file=log)
                if answer==z3.unknown:
                    reason = solver.reason_unknown()
                    raise Incomplete("TIMEOUT" if "timeout" in reason else "UNKNOWN",reason)
                if answer==z3.sat:
                    w = evidence["witness"]
                    if not verify(self.p,self.k,w):
                        raise Incomplete("VERIFICATION_FAILED","SMT witness failed independent evaluation")
                    return w
            finally:
                solver.pop()
        return None

    def solve(self):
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
            self.locks.append(lo)
        if best["objective"]!=self.locks or not verify(self.p,self.k,best):
            raise Incomplete("VERIFICATION_FAILED","invalid final vector")
        return dict(best,status="OPTIMAL",levels=proof,verified=True)


def solve(spec, mode, b, output, deadline):
    if mode not in ("adaptive","full","fixed") or (mode=="fixed") != (b is not None) or b is not None and b<0:
        raise ValueError("conflicting b and search")
    save(output/"analysis.json",dict(backend="Z3",B=spec.B,hard=spec.hard,optional=spec.optional,
         rules=spec.rules,objectives=[asdict(g) for g in spec.goals]))
    limits = range(spec.hi+1) if mode=="adaptive" else [spec.hi if mode=="full" else min(b,spec.hi)]
    rounds = []
    last = None
    for k in limits:
        start = time.monotonic()
        run = Fixed(spec,k,output/f"round-{k}",deadline)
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
        summary = dict(B=spec.B,b=k,objective=vector,certificate=certificate,status=record["status"],
                       backend="Z3-"+z3.get_version_string(),costScope=spec.B,slotCount=spec.B,
                       elapsedMs=int((time.monotonic()-start)*1000),solverCalls=run.calls,
                       evidence=f"round-{k}/result.json")
        rounds.append(summary)
        record.update(summary)
        save(run.dir/"result.json",record)
        if certificate!="CONTINUE":
            return dict(record,rounds=rounds,requestedBinaries=b,domain="FIXED" if b is not None else "FULL_B")
    raise RuntimeError("empty domain")


def main(request,engine,mode,raw_b,quotient,ms,out):
    output = Path(out)
    deadline = time.monotonic()+int(ms)/1000
    parsing = True
    try:
        spec = Spec(Path(request))
        parsing = False
        result = solve(spec,mode,None if raw_b=="-" else int(raw_b),output,deadline)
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
    sys.exit(main(*sys.argv[1:]))
