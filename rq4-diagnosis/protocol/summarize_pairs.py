#!/usr/bin/env python3
"""Recount frozen assignments and independently adjudicated, per-tool receipts.
No formula checking or solver calls. Missing rows are not failures."""
import argparse
import collections
import csv
import json
import re
from decimal import Decimal

TOOLS={'completion_three':{'M','A','S'}, 'repair_pair':{'M','A'},
       'completion_pair_extra':{'M','A'}}
STATES={'VALID','SOE','TRANSLATION_CAPACITY','TIMEOUT','OOM','ERROR','CAPACITY','UNSAT','UNSUPPORTED','INVALID',
        'OVER_BUDGET','STRUCTURE_FAILED','VERIFY_FAILED','NO_OUTPUT'}
def check(cond,msg):
    if not cond:
        raise ValueError(msg)
def read(p):
    with open(p,encoding="utf-8-sig",newline="") as f:
        rd=csv.DictReader(f)
        check(rd.fieldnames and len(set(rd.fieldnames))==len(rd.fieldnames), 'bad header')
        for row in rd:
            check(None not in row and None not in row.values(),'unequal CSV widths')
            yield row
def count(plan,observed):
    data={}
    families=set()
    for x in read(plan):
        k=x["pack_id"]
        check(k and k not in data,"empty or duplicate pack")
        t=x["pool"]
        check(t in TOOLS and set(x["tool_order"])==TOOLS[t] and
              len(x["tool_order"])==len(TOOLS[t]), k+": tools or pool")
        check(x["task_kind"]==("repair" if t=="repair_pair" else "completion"),"wrong task")
        check(x["seed"] in {"17","41","83"} and x["grade"] in {"T","P"},k+": seed/grade")
        check(bool(re.fullmatch("[a-f0-9]{64}",x["train_bundle_sha256"])),k+": bundle hash")
        u=(x["component_id"],x["property_id"],x["task_kind"],x["seed"])
        check(all(u) and u not in families,k+": duplicate property in a block")
        families.add(u)
        data[k]=(x,{})
    check(bool(data),"empty plan, no denominators")
    actual=list(read(observed))
    check([(r['pack_id'],r['tool']) for r in actual]==[(k,a) for k,(s,_) in data.items() for a in s['tool_order']], 'order')
    for r in actual:
        k,a=r["pack_id"],r["tool"]
        check(k in data, "unplanned result "+k)
        task,vals=data[k]
        check(a in TOOLS[task["pool"]] and a not in vals,k+": duplicate or wrong tool")
        for f in ["pool","seed","grade","train_bundle_sha256"]:
            check(r[f]==task[f],k+": mismatched "+f)
        s,b=r["delivery"],r["equiv"]
        check(s in STATES and r["evidence_path"],k+": delivery or evidence")
        wall=Decimal(r['wall_s'])
        check(wall.is_finite() and wall>=0,k+": wall time")
        if s=="VALID":
            check(wall<180 and b in {"PASS","FAIL","UNKNOWN"},k+": delivery status")
            sec=Decimal(r["check_s"])
            check(sec.is_finite() and sec>=0 and (b=="UNKNOWN" or sec<=60),k+": check time")
            if b=="FAIL":
                check(r['counterexample_path'],k+": missing counterexample")
        else:
            check(b=="NA",k+": failed delivery cannot have a model verdict")
        vals[a]=(s,b)
    groups=collections.defaultdict(list)
    for k,(task,vs) in data.items():
        check(set(vs)==TOOLS[task["pool"]],k+": missing receipt")
        for other in sorted(set(vs)-{"M"}):
            groups[task["grade"],task["pool"],task["seed"],other].append((vs["M"],vs[other]))
    out=[]
    for (grade,pool,seed,tool),rows in sorted(groups.items()):
        both=m_only=b_only=neither=0
        for (_,u),(_,v) in rows:
            if u=="PASS" and v=="PASS": both+=1
            elif u=="PASS": m_only+=1
            elif v=="PASS": b_only+=1
            else: neither+=1
        delta=m_only-b_only
        um=sum(x[0][1]=="UNKNOWN" for x in rows)
        ub=sum(x[1][1]=="UNKNOWN" for x in rows)
        out.append(dict(grade=grade,interpretation="full" if grade=="T" else "partial_only",
             pool=pool,seed=seed,baseline=tool,n=len(rows),
             delivery_M=dict(collections.Counter(x[0][0] for x in rows)),
             delivery_other=dict(collections.Counter(x[1][0] for x in rows)),
             both=both,only_M=m_only,only_other=b_only,neither=neither,
             verified_M=both+m_only,verified_other=both+b_only,delta=delta,
             unknown_M=um,unknown_other=ub,possible_delta_if_resolved=[delta-ub,delta+um]))
    return out
if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("schedule")
    parser.add_argument("receipts")
    args=parser.parse_args()
    print(json.dumps(count(args.schedule,args.receipts),ensure_ascii=False,indent=2))
