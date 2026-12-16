"""Paired mechanism study. All measures are observations, never performance thresholds."""
from collections import Counter
import json
from pathlib import Path
from statistics import median
import sys
from round2_audit import load, lines, metrics, check, need, Spec
from round2_random import invoke, put

COHORT="A06 B09 B10 C10 C11 C15 K03 K11 K14".split()
AB="K01 K02 K06 K12 K14 B02 A06 C15".split()
MODES=("off","catalog","delta","both")


def measure(path,case,configuration):
    r=load(path/"result.json")
    metrics(path,r)
    qs=[q for row in r["rounds"] for q in lines((path/row["evidence"]).parent/"queries.jsonl")]
    deltas=Counter(q["status"] for q in qs if q["kind"]=="DELTA")
    digests={row["catalogSha256"] for row in r["rounds"] if "catalogSha256" in row}
    need(len(digests)<=1,path,"changed catalog")
    stable={}
    if r["engine"]=="smt":
        ss=r["sessionStats"]
        need(ss["pops"]==ss["pushes"] and ss["mode"]==configuration,path)
        for q in qs:
            key=(q["size"],q["b"] if configuration=="fresh" else None)
            need(stable.setdefault(key,q["sessionId"])==q["sessionId"],path,"session drift")
        need(len(set(stable.values()))==len(stable)==ss["instances"],path)
        if len(r["rounds"])>1 and configuration=="incremental":
            need(ss["crossRoundHits"]>0 and any(len({q["b"] for q in qs if q["sessionId"]==sid})>1
                 for sid in stable.values()),path)
    return dict(case=case,config=configuration,objective=r["objective"],status=r["status"],
                rounds=len(r["rounds"]),prefix=[[row["b"],row["status"],row["objective"]] for row in r["rounds"]],
                calls=r["solverCalls"],totalMs=r["totalMs"],compileMs=r["compileMs"],solverMs=r["solverMs"],
                verifyMs=r["verifyMs"],bytes=sum(f.stat().st_size for f in path.glob("round-*/query-*")),
                deltaSAT=deltas["SAT"],deltaUNSAT=deltas["UNSAT"],**r.get("reuseStats",{}),
                **{k:v for k,v in r.get("sessionStats",{}).items() if k!="sessions"})


def main(run,cases,out,repeat=False):
    out.mkdir()
    def guided(c,config="both",rule="enhanced"):
        return run/f"{c}_macro_guided_on_{config}_{rule}"
    def compare(rows,prefix=True):
        keys=["status","objective"]+(["prefix"] if prefix else [])
        need(all(all(r[k]==rows[0][k] for k in keys) for r in rows),rows)
        return rows
    macro={c:compare([measure(guided(c,m),c,m) for m in MODES]) for c in COHORT}
    stops={c:compare([measure(guided(c,rule=rule),c,rule) for rule in ("classic","enhanced")],False) for c in AB}
    smt={}
    for c in dict.fromkeys(COHORT+["B02","K01"]):
        rows=[]
        for mode in ("fresh","incremental"):
            d=run/f"{c}_smt_adaptive_off_{mode}"
            if not d.exists():
                d=out/d.name
                invoke(cases/(c+".json"),d,"smt","adaptive","--smt-session",mode)
            rows.append(measure(d,c,mode))
        smt[c]=compare(rows)
        compare([rows[0],macro[c][0] if c in macro else stops[c][0]],False)
    put(out/"pairs.json",dict(macro=macro,stop=stops,smt=smt))
    def totals(data):
        return {r["config"]:{key:sum(seq[i][key] for seq in data.values()) for key in r
                if type(r[key]) is int} for i,r in enumerate(next(iter(data.values())))}
    report=dict(macro=totals(macro),stop=totals(stops),smt=totals(smt),repeats={})
    for c in (("K03","K14") if repeat else ()):
        trials={m:[] for m in MODES}
        req=cases/(c+".json")
        p=Spec(req)
        for rep in range(4):
            for m in MODES[rep:]+MODES[:rep]:
                dst=out/f"{c}-{rep}-{m}"
                invoke(req,dst,"macro","guided","--reuse",m,"--stop-rule","enhanced","--sample-quotient","on")
                check(p,dst)
                row=measure(dst,c,m)
                compare([macro[c][0],row])
                trials[m].append(row)
        put(out/(c+".json"),trials)
        report["repeats"][c]={}
        for m,trial in trials.items():
            x=[q["totalMs"] for q in trial[1:]]
            center=median(x)
            report["repeats"][c][m]=dict(warmup=trial[0]["totalMs"],milliseconds=x,median=center,
                mad=median(abs(y-center) for y in x),min=min(x),max=max(x))
    need(macro["K03"][-1]["deltaSAT"]>0 and macro["K14"][-1]["deltaUNSAT"]>0,"both branches")
    put(out/"summary.json",report)
    print(json.dumps(report,indent=2))


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
