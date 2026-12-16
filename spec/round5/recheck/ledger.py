"""Recount a joint archive directly. Usage: ledger.py JOINT CLEAN-PROOF OUTPUT."""
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import sys
from xml.etree.ElementTree import parse


def read(p):
    return json.loads(p.read_bytes())


def lines(p):
    return [json.loads(s) for s in p.read_bytes().splitlines()]


def require(x, *detail):
    if not x:
        raise ValueError(detail)


def check_replay(path, base, seen):
    report=read(path/"summary.json")
    raw=read(path/"decisions.json")
    require(len(raw)==report["total"] and not report["errors"] and report["exit"]==0,path)
    counts=Counter()
    for item in raw.values():
        file=base/item["source"]
        require(file.is_relative_to(base) and file not in seen and not file.is_symlink(),file)
        seen.add(file)
        require(hashlib.sha256(file.read_bytes()).hexdigest()==item["sha256"],file)
        require(item["actual"] in ("SAT","UNSAT") and item["expected"] in (None,item["actual"]),file)
        counts[item.get("kind","decision")]+=1
    return dict(files=len(raw),kinds=dict(counts))


def release(path):
    d=path/"release"
    plan=read(d/"schedule.json")
    ledger=lines(d/"verified.jsonl")
    require([r["tag"] for r in plan]==[r["tag"] for r in ledger] and
            len(set(r["tag"] for r in plan))==len(plan),"coverage")
    results=read(d/"release.json")
    engines,roles,semantics=Counter(),Counter(),Counter()
    files=set()
    for a,r in zip(plan,ledger,strict=True):
        q=r["configuration"]
        require(a["config"]==q and r["actualCalls"]==r["completedCalls"]==r["checked"]["calls"],r["tag"])
        for k in ("caseId","semantics","sourceHash","scopePolicy","scopeSequence","effectiveScope",
                  "engine","representation","b","status","objective","witness","proofLevel","backend","evidencePath"):
            require(k in r,r["tag"],k)
        folder=d/r["evidencePath"]
        require(folder==d/"run"/a["tag"] and not folder.is_symlink(),folder)
        v=read(folder/"result.json")
        require(all(r[k]==v.get(k) for k in ("objective","status","actualCalls","witness","lastRoundCalls")),folder)
        engines[r["engine"]]+=1
        roles[q["search"]]+=1
        semantics[r["semantics"]]+=1
        if r["status"] in ("INVALID_INPUT","UNSUPPORTED"):
            require(not r["actualCalls"] and not r["certificate"] and not r["witness"],folder)
        else:
            require(r["proofLevel"]=="source-enumerated" and r["checked"]["status"]==v["status"],folder)
            for f in folder.rglob("queries.jsonl"):
                for x in lines(f):
                    if x.get("model"):
                        target=folder/x["model"]
                        require(target not in files and hashlib.sha256(target.read_bytes()).hexdigest()==x["modelHash"],target)
                        files.add(target)
    require(Counter(r["status"] for r in ledger)==results["status"],"status")
    count=results["totals"]
    for key in ["actualCalls","completedCalls","lastRoundCalls","controlCalls"]:
        require(sum(r[key] for r in ledger)==count[key],key)
    replay=lines(d/"replay.jsonl")
    checked=set()
    for a,b in zip(replay[::2],replay[1::2],strict=True):
        p=d/a["file"]
        require(p not in checked and a["event"]=="start" and b["event"]=="end" and a["file"]==b["file"],p)
        require(hashlib.sha256(p.read_bytes()).hexdigest()==a["sha"] and
                (not b["expected"] or b["expected"]==b["status"]),p)
        checked.add(p)
    models={p for p in checked if p.is_relative_to(d/"run")}
    require(count["models"]==len(models)==count["replayed"],"model accounting")
    require(models=={f for f in (d/"run").rglob("*") if f.suffix in (".als",".smt2")},"model coverage")
    require(models==files,"model ledger",next(iter(models-files),None),next(iter(files-models),None))
    faults=read(d/"failure/summary.json")
    attacks=read(d/"mutations/rejections.json")
    require(len(ledger)==results["runs"] and len(faults)==results["failureTests"] and
            len(attacks)==results["mutations"] and all(r["reason"] for r in attacks.values()),"controls")
    cross=read(d/"cross.json")
    require(sum(row["graphs"] for row in cross.values())==results["graphs"] and len(cross)==results["tasks"],"domain")
    require(len(read(d/"fixed.json")["cases"])==results["fixedPairs"],"paired cases")
    return dict(**results,roles=dict(roles),bySemantics=dict(semantics),
                faultStatus={k:[r["status"],r["actualCalls"],r["completedCalls"]] for k,r in faults.items()},
                faultReplays=len(checked-models)),ledger


def old(path):
    d=path/"previous"
    v=d/"legacy"
    folders=[
        (v/"v1-replay",v/"v1"),(v/"r2-replay",v/"r2"),
        *((v/"new"/("replay-"+k),v/"new"/k) for k in ("G","P","TZ")),
        (d/"r4/replay",d/"r4/run"),(d/"study-replay",d/"study/run"),
        (v/"aux-replay",v),(d/"fault-replay",d),(path/"migration-replay",path)]
    seen=set()
    replays={r.relative_to(path).as_posix():check_replay(r,src,seen) for r,src in folders}
    main=read(d/"joint.json")
    require(read(path/"attribution/summary.json")==main["audit"],"independent vs instantiated")
    records=read(d/"certificates/records.json")
    attributed=read(path/"recompiled.json")
    require({k for k,v in records.items() if v.get("sourceTransformation")}==set(attributed),"attributed coverage")
    require(all(v["modelAttribution"]=="reconstructed" and v["decisions"]==records[k]["decisions"]
                for k,v in attributed.items()),"model sizes")
    require(all(not read(f) for f in [d/"certificates/errors.json",path/"attribution/errors.json"]),"unverified")
    group={}
    for key,n in main["audit"]["calls"].items():
        rows=[v for k,v in records.items() if k.startswith(key+"/")]
        require(len(rows)==n,key)
        group[key]=dict(configurations=n,status=dict(Counter(r["status"] for r in rows)),
                        models=sum(r.get("decisions",0) for r in rows))
    unusual={}
    for x in (d/"faults",v/"faults",v/"project/boundaries"):
        for f in x.rglob("result.json"):
            if f.parent.name.startswith("round-"): continue
            r=read(f)
            if r.get("status") in ("ERROR","UNKNOWN","TIMEOUT","VERIFICATION_FAILED"):
                require(not r.get("certificate") and not r.get("verified"),f)
                unusual[f.parent.relative_to(d).as_posix()]=r["status"]
    g=read(v/"graphs/comparison.json")
    require(all(r["agree"] for r in g.values()),"fixed truth")
    graphs=[len(g),read(v/"new/graphs/summary.json")["checked"],read(v/"templates/summary.json")["checked"],
            read(d/"r4/graphs/summary.json")["checked"]]
    require(graphs==[85,316,145,220],"old fixed graphs",graphs)
    return dict(groups=group,graphControls=graphs,failures=unusual,mutations=len(read(d/"attacks/attacks.json")),
                hiddenConditions=len(read(path/"legacy-attacks/results.json")),audit=main["audit"],
                replayLedger=replays,allReplayFiles=len(seen))

def count_clean(d):
    tests=[]
    for f in sorted((d/"surefire").glob("TEST-*.xml")):
        for t in parse(f).getroot().iter("testcase"):
            require(not any(t.find(k) is not None for k in ("skipped","error","failure")),f)
            tests.append((t.get("classname"),t.get("name")))
    require(len(set(tests))==len(tests)==139,"constrained JUnit")
    v=read(d/"run/summary.json")
    require(v["calls"]==v["passed"]==len(read(d/"certificates.json")) and not v["failed"],"clean checks")
    require(read(d/"planning/plan.json")["dispatched"]==0,"planning only")
    seen=set()
    repeats=[check_replay(d/"replay",d/"run",seen),check_replay(d/"aux-replay",d,seen)]
    require("clean constrained checks passed" in (d/"run.log").read_text(errors="replace"),"run did not finish")
    return dict(junit=len(tests),legacySubset=v,graphs=read(d/"graphs/summary.json")["checked"],
                mutations=len(read(d/"attacks/attacks.json")),replays=repeats)


def account(j,c):
    before=read(j/"before.json")
    report=read(j/"joint.json")
    require(before==read(j/"after.json") and before["head"]==report["head"],"identity")
    require(not any(report[k] for k in ("formalDispatch","plainDispatch","originalsDispatched")),"dispatch")
    commands=lines(j/"commands.jsonl")
    require(Counter(q["log"] for q in commands if q["event"]=="START")==
            Counter(q["log"] for q in commands if q["event"]=="END" and q["exit"]==0),"exit")
    inventory=read(j/"inventory/constrained.json")
    for k in ("constrained.json","blocks.json","plain-hashes.json"):
        require(read(j/"inventory"/k)==read(c/"inventory"/k),k)
    native=list(csv.DictReader((j/"native.log").open(),delimiter="\t"))
    cases=read(j/"independent.json")
    result,runs=release(j)
    repeat,reruns=release(c)
    columns="tag configuration engine semantics status objective effectiveScope scopeSequence sourceHash".split()
    require([[r[k] for k in columns] for r in runs]==[[r[k] for k in columns] for r in reruns],"repeat")
    original=old(j)
    migration=[read(f) for f in sorted((j/"migration").glob("*/result.json"))]
    verified=read(j/"migration.json")
    require(len(migration)==len(verified)==16,"legacy migration")
    return dict(implementation=report["head"],measuredFiles=len(before["source"]),
                coverage=dict(originals=len(inventory)+len(read(j/"inventory/plain-hashes.json")),static=len(inventory),
                              positive=sum(v["positives"] for v in inventory.values()),
                              negative=sum(v["negatives"] for v in inventory.values()),
                              formal=report["formalDispatch"],plain=report["plainDispatch"],learned=report["originalsDispatched"]),
                native=dict(rows=len(native),outcomes=dict(Counter(v["result"] for v in native)),
                            phase=dict(Counter(v["phase"] for v in native))),
                directed=dict(total=len(cases),prefixes=sum(len(v.get("prefixes",{})) for v in cases.values()),
                              graphs=sum(sum(v.get("histogram",{}).values()) for v in cases.values())),
                original=original,migration=dict(Counter(x["status"] for x in migration)),
                release=result,clean=dict(**count_clean(c),release=repeat,agreement=len(runs)))


if __name__=="__main__":
    root,clean,target=map(Path,sys.argv[1:])
    data=account(root,clean)
    target.write_bytes((json.dumps(data,sort_keys=True,indent=2)+"\n").encode())
    print(data["implementation"],"accounted",data["release"]["runs"],data["original"]["allReplayFiles"])
