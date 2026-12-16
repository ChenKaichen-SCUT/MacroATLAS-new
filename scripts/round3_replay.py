"""Replay auxiliary checks. Each input is a separate occurrence, even for identical text."""
from pathlib import Path
import hashlib,json,os,re,subprocess,sys
from collections import Counter
from round3_graphs import ROOT,save


def run(out,kit,*dirs):
    sys.path.insert(0,str(kit/"checks"))
    import z3
    out.mkdir()

    records={}
    jobs=[]
    declared=set()
    def register(model,expected,kind):
        assert model not in declared and model.exists(),model
        declared.add(model)
        tag=str(len(records))
        data=model.read_bytes()
        entry=records[tag]=dict(source=str(model.relative_to(out.parent)),kind=kind,
                sha256=hashlib.sha256(data).hexdigest(),expected=expected)
        if model.suffix==".smt2":
            assert data.count(b"(check-sat)")==1,model
            solver=z3.Solver()
            solver.set(timeout=120000)
            solver.from_string(data.decode())
            entry["actual"]=str(solver.check()).upper()
        else:
            name=tag+".als"
            (out/name).write_bytes(data)
            jobs.append(name)
    for base in dirs:
        assert base.exists(),base
        for p in sorted(base.rglob("*.jsonl")):
            if p.name not in {"queries.jsonl","smt.jsonl"}:continue
            for i,s in enumerate(p.read_text().splitlines()):
                row=json.loads(s)
                if row.get("kind")=="ENUMERATION":
                    assert row["complete"] and "model" not in row,p
                    continue
                if not row.get("model") and not (p.parent/f"query-{i}.als").exists():
                    assert row.get("status") not in ("SAT","UNSAT"),p
                    continue
                model=p.parent/(row.get("model") or f"query-{i}.als")
                status=str(row.get("backendStatus") or row.get("status")).upper()
                known=status in {"UNSAT","SAT"}
                assert known or "fault" in str(p),p
                register(model,status if known else None,"decision" if known else "injected failure")
        for model in sorted(base.rglob("*.als")):
            if model in declared:continue
            match=re.fullmatch(r"(\w+)_scope_\d+(?:_(\w+))?\.als",model.name)
            if match:
                info=json.loads((model.parent/"result.json").read_bytes())
                score=int(info.get("objectivePrimary") or 0)
                tail=match[2] or ""
                status=info["status"] in ("SAT","OPTIMAL")
                if tail.startswith("bound_"):status &= score>=int(tail[6:])
                if tail=="all_kept":
                    facts=(model.parent.parent/"input.trace").read_text().split("maxsome[2]")[-1]
                    status &= score>=facts.count("->")
                if tail=="has_kept":status &= score>=1
                register(model,"SAT" if status else "UNSAT","legacy scope")
            elif model.name=="macro_model.als":
                assert any(model.read_bytes()==m.read_bytes() for m in model.parent.glob("*_scope_*.als")),model
            elif model.name=="model.als" and "emit" in model.parent.name:
                assert (base/"summary.json").is_file()
                register(model,json.loads((base/"summary.json").read_bytes())["emitted"][str(model.relative_to(base))],"emission")
            else:
                assert not model.name.startswith("query-") or "fault" in str(model),model
                register(model,None,"diagnostic export")
        for p in sorted(base.rglob("*.smt2")):
            if p not in declared:
                assert "fault" in str(p),p
                register(p,None,"injected failure")
    (out/"models.txt").write_text("\n".join(jobs)+"\n")
    cmd=["java","-Xmx1400m","-cp",str(ROOT/"lib/AlloyMax-1.0.3.jar"),str(ROOT/"scripts/ReplayAux.java"),"models.txt"]
    save(out/"command.json",cmd)
    with (out/"raw.log").open("w") as log,(out/"java.log").open("w") as err:
        run=subprocess.run(cmd,stdout=log,stderr=err,cwd=out)
    for line in (out/"raw.log").read_text().splitlines():
        name,result=line.split()
        records[Path(name).stem]["actual"]=result
    errors=[k for k,x in records.items() if x.get("actual") not in ("SAT","UNSAT") or
            x["expected"] and x["actual"]!=x["expected"]]
    summary=dict(total=len(records),status=Counter(x["kind"] for x in records.values()),errors=errors,exit=run.returncode)
    save(out/"decisions.json",records)
    save(out/"summary.json",summary)
    print(json.dumps(summary))
    assert not errors and run.returncode==0


if __name__=="__main__":
    run(*[Path(p).resolve() for p in sys.argv[1:]])
