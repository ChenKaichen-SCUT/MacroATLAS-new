"""Independent certificate reader. Re-derive from the request, never from JVM analysis or fixtures."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys

from solve_extensions import aggregate, ROOT
sys.path.insert(0,str(ROOT/"baselines/oracle"))
from extension_spec import Spec, FULL, OP
from extension_verify import verify
from rq1_exact_smt import BINARY


def load(path):
    return json.loads(path.read_bytes())


def lines(path):
    return [json.loads(s) for s in path.read_text().splitlines()]


def need(ok,*why):
    if not ok:
        raise ValueError(why)


def derive(p):
    binary={FULL[o] for o in p.task.operators if o in BINARY}
    labels={FULL[o] for o in p.task.operators}
    # Names here have already passed the independent reachability check.
    lo={o:list(p.hard.values()).count(o) for o in labels}
    hi=dict.fromkeys(labels,p.B)
    required=set()
    for rule,*args in p.rules:
        if rule=="root_kind":
            lo[args[0]]=max(1,lo[args[0]])
        if rule in ("root","reach","below","direct"):
            child=args[-1] if rule=="direct" else args[0]
            if child in p.aps:
                required.add(child)
        if rule=="count":
            op,cmp,n=args
            if cmp[0] in ">=":
                lo[op]=max(lo[op],min(p.B+1,n+(cmp==">")))
            if cmp[0] in "<=":
                hi[op]=min(hi[op],n-(cmp=="<"))
    leaves=max(1,len(required))
    unary=sum(lo[o] for o in labels-binary)
    d=sum(lo[o] for o in binary)
    left=max(leaves-1,d)
    right=min(p.hi,p.B-leaves-unary,sum(hi[o] for o in binary))
    return dict(leafMin=leaves,unaryMin=unary,binaryMin=d,kMin=left,kMax=right,
                infeasible=left>right or any(lo[o]>hi[o] for o in labels),
                requiredAP=sorted(required),lower=lo,upper=hi)


def key(p,vector):
    return tuple(-v if g.maximum else v for g,v in zip(p.goals,vector,strict=True))


def metrics(folder,r):
    need(r["metricsComplete"] and r["metricsVersion"]==2,folder)
    for k,v in aggregate(r).items():
        need(type(r[k]) is int and r[k]==v>=0,folder,k)
    need(r["totalMs"]>=r["elapsedMs"],folder)
    seq=0
    for row in r["rounds"]:
        b=row["b"]
        root=folder/f"round-{b}"
        detail=load(root/"result.json")
        need(all(detail[k]==v for k,v in row.items()),folder,b)
        need(row["elapsedMs"]==sum(row[k] for k in ("compileMs","solverMs","verifyMs")),folder,b)
        queries=lines(root/"queries.jsonl")
        events=lines(root/"events.jsonl")
        need(len(queries)==row["solverCalls"] and len(events)==2*len(queries),folder,b)
        need(len(list(root.glob("query-*")))==(0 if r["engine"]=="tiny" else len(queries)),folder,b)
        for j,q in enumerate(queries):
            seq+=1
            a,z=events[2*j:2*j+2]
            need(a["callId"]==z["callId"]==q["callId"]==seq and a["event"]=="START" and
                 z["event"]=="RETURN" and z["backendStatus"]==q["backendStatus"]==q["status"],folder,b,j)
    need(seq==r["solverCalls"],folder)


def local(p,b,d,qs,old,delta):
    v=d["objective"]
    if d["status"]=="OPTIMAL":
        need(verify(p,b,d),b,"final witness")
        need(old is None or key(p,v)<=key(p,old["objective"]),b,"monotonicity")
    else:
        need(d["status"]=="UNSAT" and old is None and len(qs)==1 and qs[0]["status"]=="UNSAT"
             and qs[0]["probe"] is None and not qs[0]["locks"],b,"local UNSAT")
        return
    for q in qs:
        need(q["status"] in ("SAT","UNSAT"),b)
        if q["status"]=="SAT":
            x=q["objective"]
            need(verify(p,b,dict(q["witness"],objective=x)) and x[:len(q["locks"])]==q["locks"],b,"query witness")
            if t:=q.get("probe"):
                j=t["level"]
                need(len(q["locks"])==j and (x[j]>=t["value"] if t["relation"]==">=" else x[j]<=t["value"]),b,"threshold")
    need([i for i,q in enumerate(qs) if q["kind"]=="DELTA"]==([0] if delta else []),b,"delta count")
    seed=qs[0]
    need(not seed["locks"] and seed["probe"] is None,b,"initial probe")
    if delta:
        need(seed["incumbent"]==old["objective"] and seed["previousB"]==b-1,b,"prior")
        if seed["status"]=="UNSAT":
            need(len(qs)==1 and seed["witness"] is None and seed["objective"] is None,b,"delta ledger")
            need(all(d[k]==old[k] for k in ("dag","bindings","objective","originB")),b,"inheritance")
            need(d["levels"]==[dict(kind="DELTA_EXCLUSION",priorProof=f"round-{b-1}/result.json",
                                    exclusion=f"round-{b}/query-0.als",originB=old["originB"],
                                    incumbent=old["objective"])],b,"proof chain")
            return
        need(seed["witness"]["binaryUsed"]==b and key(p,seed["objective"])<key(p,old["objective"]),b,"strictness")
    need(seed["status"]=="SAT" and d["originB"]==b and len(d["levels"])==len(p.goals),b,"local proof")
    for i,g in enumerate(p.goals):
        level=d["levels"][i]
        lower,upper=int(g.kind=="min-size"),g.upper(p.B)
        need(level["previous"]==v[:i] and level["locked"]==v[i] and level["range"]==[lower,upper]
             and level["direction"]==("MAX" if g.maximum else "MIN") and level["level"]==i,b,i,"lock")
        if v[i]==(upper if g.maximum else lower):
            need(level["exclusion"]=="RANGE",b,i,"extreme")
        else:
            val=v[i]+(1 if g.maximum else -1)
            rel=">=" if g.maximum else "<="
            need(level["exclusion"]==f"UNSAT {rel} {val}" and any(
                q["status"]=="UNSAT" and q["locks"]==v[:i] and q["kind"]=="DECISION" and
                q["probe"]==dict(level=i,relation=rel,value=val) for q in qs),b,i,"exclusion")


def check(p,folder,top=None,proof=None):
    r=top or load(folder/"result.json")
    z=proof or load(folder/"bound-proof.json")
    plan=derive(p)
    for obj in (z["binaryPlan"],r["binaryPlan"],load(folder/"analysis.json")["binaryPlan"]):
        for k,value in plan.items():
            need(obj[k]==value and type(obj[k]) is type(value),k,obj[k],value)
    enhanced=r["stopRule"]=="enhanced"
    prefix=[len(g.items) if g.kind.startswith("retain-") else
            plan["upper" if g.maximum else "lower"][g.op] if enhanced else
            p.B if g.maximum else 0 for g in p.goals[:-1]]
    need(z["K0"]==p.hi and z["extrema"]==prefix and z["stopRule"]==r["stopRule"] and
         z["directions"]==["MAX" if g.maximum else "MIN" for g in p.goals],folder,"extrema")
    prior=last=b=residual=None
    cert="STATIC_UNSAT" if plan["infeasible"] else "CONTINUE"
    refs=[]
    for i,row in enumerate(r["rounds"]):
        b=row["b"]
        need(cert=="CONTINUE" and b==plan["kMin"]+i<=plan["kMax"],b,"sequence")
        refs.append(dict(b=b,proof=f"round-{b}/result.json",queries=f"round-{b}/queries.jsonl"))
        last=load(folder/refs[-1]["proof"])
        qs=lines(folder/refs[-1]["queries"])
        local(p,b,last,qs,prior,prior is not None and r["reuse"] in ("both","delta"))
        residual=b+1+plan["leafMin"]+plan["unaryMin"] if enhanced else b+2
        if last["status"]=="OPTIMAL":
            prior=last
            v=last["objective"]
            if v[:-1]==prefix and v[-1]<=residual:
                cert="GUIDED_PREFIX_BOUND" if prefix else "GUIDED_SIZE_BOUND"
        if b==plan["kMax"]:
            cert="GUIDED_EXHAUSTED"
        need(cert==row["certificate"],b,"stopping")
    need(cert!="CONTINUE" and r["certificate"]==cert==z["certificate"],folder,"final certificate")
    need(z["lastB"]==r.get("b")==b and z["rounds"]==refs and z["residual"]==residual,folder,"coverage")
    need(z["objective"]==r["objective"]==(last["objective"] if last else None),folder,"objective")
    need((r["status"]=="UNSAT" and r["dag"] is None and prior is None) or
         (r["status"]=="OPTIMAL" and prior and verify(p,b,r)),folder,"final status")
    return True


def historical(root):
    summary={}
    for mode in ("adaptive","full"):
        records=[load(d) for d in sorted(root.glob(f"*-macro-{mode}-B-on/result.json"))]
        rows=[r for r in records if r["status"] in ("OPTIMAL","UNSAT")]
        counts=[len(rows),sum(r["solverCalls"] for r in rows),sum(aggregate(r)["solverCalls"] for r in rows)]
        need(counts==([36,102,234] if mode=="adaptive" else [36,104,104]),counts)
        summary[mode]=dict(tasks=counts[0],oldTop=counts[1],recovered=counts[2])
    c=load(root/"C15-macro-adaptive-B-on/result.json")
    pairs=[[r["solverCalls"],r["elapsedMs"]] for r in c["rounds"]]
    need(pairs==[[1,797],[5,505],[7,291],[7,208]] and c["totalMs"]==2547,pairs)
    need(aggregate(c)["solverCalls"]==20 and aggregate(c)["elapsedMs"]==1801 and aggregate({"solverCalls":7}) is None,"recovery")
    summary.update(C15=dict(rounds=pairs,totalMs=c["totalMs"],calls=20,elapsed=1801),missingRounds=None)
    return summary


def audit(run,cases,archive):
    stats=Counter()
    for path in sorted(run.glob("*/result.json")):
        r=load(path)
        metrics(path.parent,r)
        stats["jobs"]+=1
        stats["calls_"+r["engine"]]+=r["solverCalls"]
        stats[r["status"]]+=1
        if r["status"] in ("UNSUPPORTED","INVALID_INPUT"):
            need("offset" in r["diagnostic"] and r["totalSolverCalls"]==0,path)
            continue
        req=cases/(path.parent.name.split("_")[0]+".json")
        p=Spec(req)
        need(sha256(req.read_bytes()).hexdigest()==r["requestSha256"],path)
        if r["search"]=="guided":
            check(p,path.parent)
            stats["certificates"]+=1
    rejects={}
    for case,what in [("B02","missing AP"),("B03","duplicate endpoint"),("K12","upper"),("C15","priority"),("K02","last b")]:
        folder=run/(case+"_macro_guided_on_both_enhanced")
        p=Spec(cases/(case+".json"))
        z=deepcopy(load(folder/"bound-proof.json"))
        plan=z["binaryPlan"]
        if what=="missing AP":
            plan["requiredAP"].pop()
        elif what=="duplicate endpoint":
            plan["requiredAP"].append(plan["requiredAP"][0])
        elif what=="upper":
            plan["upper"]["F"]+=1
        elif what=="priority":
            z["objective"][0]+=1
        else:
            z["lastB"]+=1
        try:
            check(p,folder,proof=z)
        except ValueError as exc:
            rejects[what]=str(exc)
        else:
            raise AssertionError(what)
    need(stats["jobs"]==327 and len(rejects)==5,stats)
    return dict(current=stats,tamperingRejected=rejects,historical=historical(archive))


if __name__=="__main__":
    print(json.dumps(audit(*map(Path,sys.argv[1:])),indent=2))
