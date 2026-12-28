#!/usr/bin/env python3
"""Offline consistency checks and exact grouping for a completed run. Does not solve or validate formulas."""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from statistics import median
from verify_plan import check, require

LIMIT = 180_000_000_000
STATES = "NO_CLAIM INVALID_WITNESS VALUE_MISMATCH FEASIBLE_ONLY OPT_CONFIRMED BETTER_FOUND UNSAT_CONFIRMED FALSE_UNSAT UNRESOLVED".split()
UNUSABLE = {"PROTOCOL_UNAVAILABLE","CAPTURE_ERROR","INTERRUPTED","HARNESS_ERROR","INCOMPLETE_PROTOCOL"}
OK = {"OK","EXPECTED_STOP"}

def unique(items):
    rec={}
    for k,v in items:
        require(k not in rec,"repeated JSON key "+k)
        rec[k]=v
    return rec

def load(path, plan, keys):
    with path.open(encoding="utf-8") as f:
        series=[json.loads(line,object_pairs_hook=unique) for line in f]
    require(len(series)==len(plan), str(path)+" must have %d records"%len(plan))
    for r,s in zip(series,plan):
        require(all(r[k]==s[k] for k in keys), "order or identity mismatch "+str(s))
        require(type(r["evidence"]) is str and r["evidence"].strip(),"missing evidence "+s["task_id"])
        r["_track"]=s.get("track")
    return series

def flag(x):
    return type(x) is bool

def audit_learning(r):
    sid=r["slot_id"]
    start,protocol,d=(r[k] for k in ("started","protocol_ok","delivered"))
    v,c,h=(r[k] for k in ("source_valid","report_ok","expected_hit"))
    stop=r["termination"]
    claim=r["claim"]
    ns=r["wall_ns"]
    require(all(map(flag,(start,protocol,d))),sid+" invalid booleans")
    require(type(stop) is str and stop.strip(),sid+" missing termination")
    require((type(ns) is int and ns>0) if start else ns is None,sid+" wrong clock")
    require(not protocol or (start and stop not in UNUSABLE),sid+" protocol")
    require(not d or (start and ns<=LIMIT and stop in OK),sid+" invalid delivery")
    require(claim in {"OPTIMAL","UNSAT","FEASIBLE","NONE"},sid+" invalid claim")
    if r["tool"]!="M":
        require(claim=="NONE",sid+" baseline cannot supply M claim")
    elif protocol:
        require((claim in {"OPTIMAL","FEASIBLE"})==d,sid+" wrong M claim")
        if claim=="UNSAT":
            require(stop in {"OK","UNSAT"} and ns<=LIMIT,sid+" late/failed UNSAT")
    if d and protocol:
        require(flag(v) and flag(c),sid+" unchecked")
        require(flag(h) if r["_track"]=="constrained" else h is None,sid+" hit")
        if r["tool"]=="F" and r["_track"]=="constrained":
            require(h is True,sid+" F requires an expected match")
    elif not d:
        require(v is None and c is None and h is None,sid+" checks without delivery")
    if stop=="EXPECTED_STOP":
        require(r["tool"]=="F" and r["_track"]=="constrained" and d and h is True,sid+" stop")
    r["_pass"]=protocol and d and v is True and c is True
    r["_hit"]=r["_pass"] and h is True

def audit_oracle(q,m):
    sid=q["check_id"]
    n=q["check_count"]
    a=q["answer"]
    st=q["rq1_status"]
    claim=m["claim"]
    require(type(n) is int and n in (0,1),sid+" extra SMT check")
    require(a in {"SAT","UNSAT","UNKNOWN","TIMEOUT","ERROR","NOT_RUN"},sid+" answer")
    require(a not in {"SAT","UNSAT","UNKNOWN"} or n==1,sid+" missing check")
    require(a!="NOT_RUN" or n==0,sid+" check should be absent")
    require(st in STATES,sid+" invalid RQ1 status")
    if not m["protocol_ok"]:
        require(n==0 and st=="UNRESOLVED",sid+" bad protocol")
        return
    if claim=="NONE":
        want="NO_CLAIM"
    elif claim!="UNSAT" and m["source_valid"] is False:
        want="INVALID_WITNESS"
    elif claim!="UNSAT" and m["report_ok"] is False:
        want="VALUE_MISMATCH"
    elif claim=="FEASIBLE":
        want="FEASIBLE_ONLY"
    elif a=="UNSAT":
        want="OPT_CONFIRMED" if claim=="OPTIMAL" else "UNSAT_CONFIRMED"
    elif a=="SAT" and q.get("counterexample_verified") is True:
        want="BETTER_FOUND" if claim=="OPTIMAL" else "FALSE_UNSAT"
    else:
        want="UNRESOLVED"
    require(st==want,sid+" expected status "+want)
    if st in {"NO_CLAIM","FEASIBLE_ONLY","INVALID_WITNESS","VALUE_MISMATCH"}:
        require(n==0 and a=="NOT_RUN",sid+" unwanted SMT query")
    if st=="UNRESOLVED":
        require(a!="NOT_RUN" or q.get("reason"),sid+" explain missing check")
    if q.get("counterexample_verified") is True:
        require(a=="SAT" and n==1,sid+" missing SAT response")

def write(path,rows):
    with path.open("x",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

def capped(rows,tag):
    return "%.9f"%(sum(r["wall_ns"] if r[tag] else LIMIT for r in rows)/len(rows)/1e9)

def by_performance(runs):
    table=[]
    for track,tools in [("plain","MAF"),("constrained","MAFS")]:
        parts={a:[r for r in runs if r["_track"]==track and r["tool"]==a] for a in tools}
        m={r["task_id"]:r for r in parts["M"]}
        for a in tools:
            rows=parts[a]
            eligible=all(r["protocol_ok"] for r in rows)
            paper=eligible and track=="constrained"
            paired=eligible and a!="M" and all(z["protocol_ok"] for z in m.values())
            ratios=[r["wall_ns"]/m[r["task_id"]]["wall_ns"] for r in rows
                    if r["_pass"] and m[r["task_id"]]["_pass"]] if paired else []
            table.append(dict(track=track,tool=a,N=len(rows),started=sum(r["started"] for r in rows),
                protocol_issues=sum(not r["protocol_ok"] for r in rows),
                Solved=sum(r["_pass"] for r in rows) if eligible else "NA",
                Avg180_s=capped(rows,"_pass") if eligible else "NA",
                jointly_solved_vs_M=len(ratios) if paired else "NA",
                median_baseline_over_M="%.9f"%median(ratios) if ratios else "NA",
                ExpectedSolved=sum(r["_hit"] for r in rows) if paper else "NA",
                ExpectedAvg180_s=capped(rows,"_hit") if paper else "NA"))
    return table

def by_correctness(qu,m_by_slot):
    table=[]
    for grp in ("plain","constrained","all"):
        items=[q for q in qu if grp=="all" or m_by_slot[q["m_slot"]]["_track"]==grp]
        m=[m_by_slot[q["m_slot"]] for q in items]
        c=Counter(q["rq1_status"] for q in items)
        table.append(dict(track=grp,N=len(items),protocol_issues=sum(not r["protocol_ok"] for r in m),
             M_delivered=sum(r["delivered"] for r in m),
             M_source_valid=sum(r["source_valid"] is True for r in m),
             M_claim_optimal=sum(r["claim"]=="OPTIMAL" for r in m),
             M_claim_unsat=sum(r["claim"]=="UNSAT" for r in m),
             SMT_checks=sum(q["check_count"] for q in items),
             **{status:c[status] for status in STATES}))
    return table

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runs",type=Path,required=True)
    p.add_argument("--rq1",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True,help="new empty directory")
    args=p.parse_args()
    _,lr,qr=check()
    runs=load(args.runs,lr,("slot_id","task_id","tool","original_sha256"))
    qu=load(args.rq1,qr,("check_id","task_id","m_slot","original_sha256"))
    for r in runs:
        audit_learning(r)
    m={r["slot_id"]:r for r in runs if r["tool"]=="M"}
    for q in qu:
        audit_oracle(q,m[q["m_slot"]])
    t1=by_correctness(qu,m)
    t2=by_performance(runs)
    args.out.mkdir(exist_ok=False,parents=True)
    write(args.out/"rq1.csv",t1)
    write(args.out/"rq2.csv",t2)
    issues=sum(not r["protocol_ok"] for r in runs)
    faults=sum(t1[-1][k] for k in ("INVALID_WITNESS","VALUE_MISMATCH","BETTER_FOUND","FALSE_UNSAT"))
    print("Ledger shape and status checks only. No semantic or proof verification.")
    print("protocol_issues=%d | RQ1 errors=%d | unresolved=%d" %
          (issues,faults,t1[-1]["UNRESOLVED"]))
    if issues:
        raise SystemExit("INCOMPLETE_PROTOCOL: inspect original receipts")
if __name__=="__main__":
    main()
