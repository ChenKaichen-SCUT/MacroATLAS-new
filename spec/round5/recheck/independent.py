"""Additional checks on the joint evidence. Run with ROOT KIT JOINT OUTPUT."""
from pathlib import Path
import sys, json, csv, re
from itertools import product
import hashlib

base,kit,joint,out=map(lambda x:Path(x).resolve(),sys.argv[1:])
sys.path[:0]=[str(base/"scripts"),str(base/"method")]
from audit5 import source, model
from audit5.certificate import verify, lines
from release import frontend,domain

same=model.same
read=model.read
check=source.check


def scope_tables():
    n=0
    records={}
    # Each command is inspected before SAT solving, including negative decisions.
    tables=sorted((joint/"native").glob("*/*.scope"))
    for f in tables:
        if f.stem=="K0" or f.parent.stem=="K0": continue
        name,s=f.stem.split("-") if "-" in f.stem else (f.parent.name,int(f.stem))
        p=frontend.load(next(kit.glob("*/cases/"+name+".json")))[-1]
        a=domain.allocate(p,int(s))
        sigs=a["signatures"]
        text=f.read_text()
        check("bits=4 " in text,"width")
        seen={}
        for row in text.split("name\tscope\texact\tlower\tupper\n")[1].splitlines():
            sym,cap,exact,low,up=row.split("\t")
            sym=sym.removeprefix("this/")
            sal=[int(cap),exact=="true",int(low),int(up)]
            if sym in sigs:
                z=sigs[sym]
                pred=[z[k] for k in ("cap","exact","mandatory","available")]
            else:
                family,k=re.fullmatch("(T|PT|NT)([0-9]+)",sym).groups()
                check(int(k)<a["families"][family],sym)
                pred=[1,True,1,1]
            same(sal,pred,sym)
            seen[sym]=pred
            n+=1
        same(len(seen),len(sigs)+sum(a["families"].values()),name)
        records[f"{name}-{s}"]=seen
    check(len(records)==36 and n==577,"native signature inventory",n,len(records))
    return dict(requests=len(records),checked=n,tables=records)


def operators():
    # Rows are two-column AP assignments. Independent weak-until and release
    # greatest fixed points are compared to transformed DAGs at all positions.
    total=0
    edges={}
    for op in ("WU","R"):
        nodes=[["x0",[]],["x1",[]]]
        if op=="WU":
            nodes+=[["Until",[0,1]],["G",[0]],["Or",[2,3]]]
        else:
            nodes+=[["Neg",[0]],["Neg",[1]],["Until",[2,3]],["Neg",[4]]]
        edges[op]=dict(before=[3,2],after=[len(nodes),sum(len(args) for k,args in nodes)],dag=nodes)
        for h in range(1,6):
            for j in range(h):
                for t in product(("00","01","10","11"),repeat=h):
                    vector=[True]*h
                    for _ in range(h):
                        z=vector[1:]+[vector[j]]
                        if op=="WU":
                            vector=[b=="1" or (a=="1" and y) for (a,b),y in zip(t,z)]
                        else:
                            vector=[b=="1" and (a=="1" or y) for (a,b),y in zip(t,z)]
                    for i,value in enumerate(vector):
                        trace=list(t[i:]) if i<=j else list(t[i:])+list(t[j:i])
                        p=dict(traces=[[value,max(0,j-i),trace]])
                        same(source.samples(p,nodes,len(nodes)-1),[True],op)
                        total+=1
    return dict(positionChecks=total,transformations=edges)


def controls():
    # Retain every observable difference. No filtered graph becomes a premise.
    paths=joint/"release"
    inputs=paths/"inputs"
    cases={}
    for k,w,v,reason in [
        ("macro","FFGF","FGFF","both invisible and substitutable here"),
        ("frequency","FFGF","FGGG","frequency"),
        ("adjacency","FFGF","FGFF","incidence"),
        ("equality","FG","FF","singleton equality"),
        ("eq-guard","FG","FF","score activation"),
        ("word1","XXX","XFF","same on one shape"),
        ("word2","XXX","XFF","re-evaluate on changed shape")]:
        f=inputs/(k+".json")
        p=source.read(f)
        plan=read(next((paths/"run"/(k+"-macro")).glob("scope-*/observation-plan.json")))
        def show(word):
            g=dict(nodes=[["x0",[]]]+[[letter,[i]] for i,letter in enumerate(reversed(word))],
                   names={},root=len(word))
            v=source.verify_graph(p,p["B"],g)
            return dict(word=word,structural=v["structural"],objective=v["objective"],
                        table=model.action(tuple(word),plan["shapes"]))
        a,b=show(w),show(v)
        cases[k]=dict(plan=plan["reason"],explanation=reason,left=a,right=b)
        if k in ("frequency","adjacency","equality"):
            check(a["structural"] and not b["structural"] and a["table"]==b["table"],k)
        if k=="eq-guard": check(a["objective"]!=b["objective"],k)
    same(cases["macro"]["left"]["table"],cases["macro"]["right"]["table"],"invisible")
    same(cases["word1"]["left"]["table"],cases["word1"]["right"]["table"],"one position")
    check(cases["word2"]["left"]["table"]!=cases["word2"]["right"]["table"],"two positions")
    return cases


def reproof():
    d=joint/"release"
    created=read(d/"generated.json")
    raw=lines(d/"verified.jsonl")
    rec={x["tag"]:x for x in raw}
    tasks=read(d/"schedule.json")
    same([x["tag"] for x in raw],[x["tag"] for x in tasks],"ledger")
    check(len(rec)==len(tasks) and set(rec)=={p.name for p in (d/"run").iterdir()},"unique folder coverage")
    models,calls=0,0
    for q in tasks:
        r=rec[q["tag"]]
        folder=d/r["evidencePath"]
        case=q["case"]
        f=d/"inputs"/case if Path(case).stem in created else next(kit.glob("*/cases/"+case))
        check(folder.is_dir() and not folder.is_symlink() and folder.name==q["tag"],"evidence path")
        result=verify(f,folder,exhaustive=True,config=q["config"])
        for key in set(result)-{"replayed"}: same(result[key],r["checked"][key],q["tag"])
        calls+=result["calls"]
        models+=result.get("models",0)
    replay=lines(d/"replay.jsonl")
    checked={}
    for a,b in zip(replay[::2],replay[1::2],strict=True):
        name=a["file"]
        check(a["event"]=="start" and b["event"]=="end" and b["file"]==name and name not in checked,"journal")
        same(a["sha"],source.sha((d/name).read_bytes()),name)
        if b["expected"]: same(b["expected"],b["status"],name)
        checked[name]=b["status"]
    same(models,sum(k.startswith("run/") for k in checked),"replay coverage")
    return dict(calls=calls,models=models,replayed=len(checked),configurations=len(tasks))


out.mkdir(parents=True,exist_ok=False)
for k,func in [("allocation",scope_tables),("rewrites",operators),("deletions",controls),("reproof",reproof)]:
    record=func()
    (out/(k+".json")).write_text(json.dumps(record,indent=2)+"\n")
    print(k,{i:x for i,x in record.items() if isinstance(x,int)},flush=True)
