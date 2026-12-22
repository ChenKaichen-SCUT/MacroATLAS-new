#!/usr/bin/env python3
"""Transport for one real extension solver invocation. All problem decisions live in the backends."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
COMPLETE = {"OPTIMAL", "UNSAT", "INVALID_INPUT", "UNSUPPORTED"}


def aggregate(record):
    """Round fields are authoritative even in the version-one archives."""
    seq = record.get("rounds")
    if not isinstance(seq,list) or record.get("metricsComplete") is False:
        return None
    calls = sum(r["solverCalls"] for r in seq)
    duration = sum(r["elapsedMs"] for r in seq)
    last = seq[-1] if seq else {}
    return dict(solverCalls=calls,totalSolverCalls=calls,elapsedMs=duration,sumRoundElapsedMs=duration,
                lastRoundSolverCalls=last.get("solverCalls",0),lastRoundElapsedMs=last.get("elapsedMs",0),
                **{k:sum(r.get(k,0) for r in seq) for k in ("solverMs","compileMs","verifyMs")})


def recover(folder):
    """The dispatch journal may end mid-write. A START alone is an upper bound."""
    rounds,progress=[],[]
    for d in sorted(folder.glob("round-*"), key=lambda f: int(f.name[6:])):
        if (d/"result.json").exists():
            try:
                rounds.append(json.loads((d/"result.json").read_bytes()))
            except ValueError:
                pass
        ids,processed=set(),set()
        for name in ("events.jsonl","queries.jsonl"):
            if not (d/name).exists():
                continue
            for raw in (d/name).read_bytes().splitlines():
                try:
                    event=json.loads(raw)
                    ids.add(event["callId"])
                    if event.get("event")!="START":
                        processed.add(event["callId"])
                except (KeyError, ValueError):
                    pass
        progress.append(dict(b=int(d.name[6:]),known=len(processed),dispatched=len(ids)))
    return dict(metricsComplete=False,rounds=rounds,progress=progress,
                knownSolverCalls=sum(x["known"] for x in progress),solverCalls=None,totalSolverCalls=None,
                sumRoundElapsedMs=None,elapsedMs=None,lastRoundSolverCalls=None,lastRoundElapsedMs=None,
                compileMs=None,solverMs=None,verifyMs=None)


def main():
    start = time.monotonic()
    p = argparse.ArgumentParser(allow_abbrev=False,description="Solve a bounded rooted LTL DAG problem. Omit b for complete adaptive search.")
    p.add_argument("--request", type=Path, required=True, help="schema 1 JSON or a direct .trace under release semantics")
    p.add_argument("--semantics", choices=["l4","atlas-release","atlas-paper-cost"], default="l4")
    p.add_argument("--materialization",choices=["full","progressive"])
    p.add_argument("--scope-policy", choices=["first-sat","final-scope"],default="final-scope")
    p.add_argument("--first-quotient", choices=["on","off"])
    p.add_argument("--block-width", choices=["narrow","enhanced","1","2","3","4"])
    p.add_argument("--time-circuit", choices=["classic","profile"])
    p.add_argument("--stride", type=int, default=1)
    p.add_argument("--findAny", action="store_true")
    p.add_argument("--expected", action="store_true")
    p.add_argument("--engine", choices=["macro", "atlas-b", "tiny", "smt"], default="macro")
    p.add_argument("--search", choices=["adaptive", "full", "fixed","guided"])
    p.add_argument("--reuse", choices=["off","catalog","delta","both"])
    p.add_argument("--stop-rule", choices=["classic","enhanced"])
    p.add_argument("--smt-session", choices=["fresh","incremental"])
    p.add_argument("--b", type=int, help="optional upper bound on reachable binary nodes, implies fixed")
    p.add_argument("--sample-quotient", choices=["on", "off"], help="second macro quotient only (default on)")
    p.add_argument("--timeout-ms", type=int, default=120000, help="one wall-clock deadline, including process start")
    p.add_argument("--output", type=Path, required=True, help="new directory for a single run")
    a = p.parse_args()
    # Reject ambiguous versioned invocations (including --key=value).
    # The oracle shim may explicitly forward the same --engine twice.
    seen = {}
    for i,token in enumerate(sys.argv[1:],1):
        if not token.startswith("--"): continue
        key,attached,value=token.partition("=")
        if key in ("--findAny","--expected"): continue
        if not attached: value=sys.argv[i+1]
        if key in ("--timeout-ms","--b","--stride"):
            value=int(value)
        if seen.setdefault(key,value)!=value:
            p.error("conflicting values for "+key)
    search = a.search or ("adaptive" if a.b is None else "fixed")
    sample = a.sample_quotient or ("on" if a.engine == "macro" else "off")
    out = a.output.resolve()
    if any(ROOT / d in (out, *out.parents) for d in ("datasets", "results")):
        p.error("output cannot be under frozen datasets or results")
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        p.error("refusing to overwrite existing output")
    if a.materialization and (a.semantics=="l4" or a.engine!="macro"):
        p.error("materialization requires Macro and explicit ATLAS semantics")
    if a.materialization and out.exists(): p.error("active output must be new")
    if a.semantics!="l4":
        sys.path[:0]=[str(ROOT/x) for x in ("method","baselines/atlas_b","baselines/oracle")]
        from release.search import config,solve
        opts=config(a.engine,search,a.semantics,a.scope_policy,a.b,a.first_quotient,sample,a.reuse,
                    a.stop_rule,a.smt_session,a.findAny,a.expected,a.stride,
                    a.block_width or "narrow",a.time_circuit or "classic",a.materialization)
        record=solve(a.request,out,opts,a.timeout_ms)
        print(json.dumps({k:record.get(k) for k in ("engine","semantics","scopePolicy","search","status","objective","certificate","diagnostic")}))
        return 0 if record["status"] in COMPLETE|{"SAT"} else 1
    if a.scope_policy!="final-scope" or a.first_quotient or a.findAny or a.expected or a.stride!=1 or a.block_width or a.time_circuit:
        p.error("release options require explicit ATLAS semantics")
    out.mkdir(parents=True, exist_ok=True)
    request = a.request.resolve()
    result = dict(engine=a.engine, search=search, sampleQuotient=sample, fallback=False,
                  semantics="l4",scopePolicy="final-scope",objectiveAdapter="L4-zero-hit-last-size",
                  status="ERROR", objective=None, dag=None, bindings={}, verified=False)
    result.update(metricsVersion=2,rounds=[],metricsComplete=True,
                  callUnit={"tiny":"ENUMERATION","smt":"Z3_CHECK"}.get(a.engine,"ALLOY_DECISION"))
    if search=="guided":
        result.update(reuse=a.reuse or "both",stopRule=a.stop_rule or "enhanced")
    if a.engine=="smt":
        result["smtSession"]=a.smt_session or "fresh"
    launched = False
    deadline = start + a.timeout_ms / 1000
    try:
        raw = request.read_bytes()
        result["requestSha256"] = hashlib.sha256(raw).hexdigest()
        (out / "request.json").write_bytes(raw)
        # Only locate the trace and envelope here. Each solver reads and validates the original JSON.
        data = json.loads(raw)
        if not isinstance(data, dict) or not isinstance(data.get("trace"), str):
            raise ValueError("need a trace path")
        result["B"] = data.get("B")
        trace = request.parent / data["trace"]
        payload = trace.read_bytes()
        result["traceSha256"] = hashlib.sha256(payload).hexdigest()
        (out / "input.trace").write_bytes(payload)
        if (search == "fixed") != (a.b is not None) or (a.b is not None and not 0 <= a.b <= 2147483647):
            raise ValueError("use --b with fixed only, in 0..2147483647")
        if a.engine != "macro" and sample != "off":
            raise ValueError("sample quotient only applies to macro")
        if (search=="guided" and a.engine!="macro" or
                search!="guided" and (a.reuse or a.stop_rule) or a.engine!="smt" and a.smt_session):
            raise ValueError("guided/reuse/stop-rule require guided macro, smt-session requires SMT")
        if a.timeout_ms < 1:
            raise ValueError("positive timeout required")
        if a.engine == "smt":
            cmd = [sys.executable, "-B", str(ROOT / "baselines/oracle/extensions.py")]
        else:
            cp = os.pathsep.join(["target/classes", "lib/AlloyMax-1.0.3.jar",
                                  (ROOT / "target/runtime-classpath.txt").read_text().strip()])
            cmd = ["java", "-Djava.library.path=./lib", "-cp", cp, "cmu.s3d.ltl.extensions.ExtensionMain"]
        cmd += [str(request), a.engine, search, str(a.b) if a.b is not None else "-", sample,
                str(max(1, int((deadline-time.monotonic())*1000))), str(out)]
        if a.engine=="smt":
            cmd += [result["smtSession"]]
        elif search=="guided":
            cmd += [result["reuse"],result["stopRule"]]
        (out / "command.json").write_text(json.dumps(cmd, indent=2))
        with (out / "backend.log").open("wb") as log:
            launched=True
            proc = subprocess.run(cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                                  timeout=max(0, deadline-time.monotonic()))
        if not (out / "engine.json").exists():
            raise RuntimeError(f"engine exited {proc.returncode} without a result, inspect backend.log")
        try:
            record = json.loads((out / "engine.json").read_bytes())
        except ValueError as exc:
            raise RuntimeError("invalid backend result") from exc
        if proc.returncode != 0 and record["status"] in COMPLETE:
            raise RuntimeError(f"inconsistent backend exit {proc.returncode}")
        result.update(record)
        if time.monotonic() >= deadline:
            raise subprocess.TimeoutExpired(cmd, a.timeout_ms / 1000)
    except subprocess.TimeoutExpired:
        result.update(recover(out))
        result.update(status="TIMEOUT", diagnostic="total request deadline expired", objective=None,
                      bindings={}, dag=None, verified=False, certificate=None)
    except (ValueError, UnicodeError) as exc:
        result.update(status="INVALID_INPUT", diagnostic=str(exc))
    except Exception as exc:
        if launched:
            result.update(recover(out))
        result.update(status="ERROR", diagnostic=str(exc))
    if result["status"] not in ("OPTIMAL","UNSAT"):
        result.update(objective=None,dag=None,verified=False,certificate=None,bindings={},levels=[])
    if result["metricsComplete"]:
        counters=aggregate(result)
        if any(key in result and result[key]!=value for key,value in counters.items()):
            result.update(status="ERROR",diagnostic="backend accounting mismatch",objective=None,dag=None,
                          verified=False,certificate=None,bindings={},levels=[])
            result.update(recover(out))
        else:
            result.update(counters)
    if result["status"] in ("OPTIMAL","UNSAT"):
        try:
            from source_proof import publish
            publish(out,result)
            if time.monotonic() >= deadline:
                raise TimeoutError("proof deadline")
        except Exception as exc:
            (out/"source-proof.json").unlink(missing_ok=True)
            result.update(status="TIMEOUT" if isinstance(exc,TimeoutError) else "ERROR",
                          diagnostic="source proof: "+str(exc),objective=None,dag=None,verified=False,
                          certificate=None,bindings={},levels=[])
    result["actualCalls"]=result.get("totalSolverCalls")
    result["totalMs"] = int((time.monotonic() - start)*1000)
    (out / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
    print(json.dumps({k: result.get(k) for k in ("engine","search","status","objective","certificate","diagnostic")}))
    return 0 if result["status"] in COMPLETE else 1


if __name__ == "__main__":
    sys.exit(main())
