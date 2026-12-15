"""Read-only secondary audit of recorded decisions. Run from the implementation directory."""
from pathlib import Path
from collections import Counter
import json,sys
from hashlib import sha256
sys.path.insert(0,str(Path("baselines/oracle").resolve()))
from extension_spec import Spec
from extension_verify import verify

if not __debug__:
    raise SystemExit("Run without Python optimization to retain all assertions")
run=Path(sys.argv[1]).resolve()
counts=Counter()
def read(p):
    return json.loads(p.read_bytes())
def inspect(folder):
    result=read(folder/"result.json")
    e=result["engine"]
    assert not result["fallback"]
    assert (folder/"backend.log").is_file()
    command=read(folder/"command.json")
    assert e in command and ("cmu.s3d.ltl.extensions.ExtensionMain" in command if e!="smt"
                             else any(arg.endswith("oracle/extensions.py") for arg in command))
    # Use only the extracted input, even on the machine that performed the original run.
    relative=command[-7].split("/extension-evidence/",1)[1]
    req=(run.parent/relative).resolve()
    assert req.is_relative_to(run.parent)
    assert sha256(req.read_bytes()).hexdigest()==result["requestSha256"]
    assert sha256((folder/"input.trace").read_bytes()).hexdigest()==result["traceSha256"]
    assert req.read_bytes()==(folder/"request.json").read_bytes()
    if result["status"] in ("INVALID_INPUT","UNSUPPORTED"):
        assert result["diagnostic"] and result.get("dag")==None and result.get("objective")==None
        counts["expectedRejections"]+=1
        return
    p=Spec(req)
    assert (folder/"analysis.json").is_file()
    counts["semanticCalls"]+=1
    counts[e]+=1
    for row in result["rounds"]:
        counts["rounds"]+=1
        path=folder/row["evidence"]
        d=read(path)
        k=d["b"]
        assert k==row["b"] and d["costScope"]==p.B and d["slotCount"]>=1 and d["elapsedMs"]>=0
        assert (d["status"],d["objective"])==(row["status"],row["objective"])
        qs=[json.loads(s) for s in (path.parent/"queries.jsonl").read_text().splitlines()]
        assert len(qs)==row["solverCalls"] and len(qs)>0
        if e=="tiny":
            assert d["backend"]=="Kotlin ordered DAG enumeration" and len(qs)==1 and qs[0]["complete"]
            counts["tinyDags"]+=qs[0]["connectedCountCompatibleDags"]
            counts["tinyBindings"]+=qs[0]["bindings"]
        else:
            if e=="macro":
                assert d["representation"]=="MACRO" and (path.parent/"fibers.txt").is_file()
                assert d["sampleFibers"]<=d["globalFibers"]
                if result["sampleQuotient"]=="off":
                    assert d["globalFibers"]==d["sampleFibers"]
                if d["globalFibers"]>d["sampleFibers"]:
                    counts["strictlyReducedRounds"]+=1
            for j,q in enumerate(qs):
                counts["decisionQueries"]+=1
                if e=="smt":
                    assert d["backend"].startswith("Z3-") and (path.parent/q["model"]).stat().st_size
                    counts["smtModels"]+=1
                else:
                    assert d["backend"]=="AlloyMax-1.0.3/SAT4J"
                    text=(path.parent/f"query-{j}.als").read_text()
                    assert ("abstract sig Anchor extends Carrier" in text)==(e=="macro")
                    assert ("DAGNode = reach + Literal" in text)==(e=="atlas-b")
                    assert "minsome " not in text and "maxsome[" not in text
                    counts["alloyModels"]+=1
                if q["status"]=="SAT":
                    w=dict(q["witness"])
                    if e!="smt":
                        w["objective"]=q["objective"]
                    assert verify(p,k,w)
                    assert q["locks"]==w["objective"][:len(q["locks"])]
                    counts["verifiedProbeWitnesses"]+=1
                else:
                    assert q["status"]=="UNSAT"
        if d["status"]=="UNSAT":
            counts["unsatRounds"]+=1
            assert not d["bindings"] and d["dag"] is None and d["objective"] is None
            if e=="smt":
                assert {q["size"] for q in qs if q["status"]=="UNSAT"}==set(range(1,p.B+1))
            elif e!="tiny":
                assert len(qs)==1 and qs[0]["status"]=="UNSAT" and not qs[0]["probe"]
        else:
            assert d["status"]=="OPTIMAL" and d["verified"] and verify(p,k,d)
            counts["verifiedRoundWitnesses"]+=1
            assert len(d["levels"])==len(p.goals)
            for j,(g,level) in enumerate(zip(p.goals,d["levels"])):
                value=d["objective"][j]
                prefix=d["objective"][:j]
                assert level["level"]==j and level["locked"]==value and level["previous"]==prefix
                assert level["direction"]==("MAX" if g.maximum else "MIN")
                assert level["range"]==[int(g.kind=="min-size"),g.upper(p.B)]
                if e=="tiny":
                    assert level["exclusion"]=="EXHAUSTIVE"
                    counts["exhaustiveLevels"]+=1
                elif value==(g.upper(p.B) if g.maximum else int(g.kind=="min-size")):
                    assert level["exclusion"]=="RANGE"
                    counts["rangeLevels"]+=1
                else:
                    threshold=value+(1 if g.maximum else -1)
                    excluded=[q for q in qs if q["status"]=="UNSAT" and q["locks"]==prefix]
                    if e=="smt":
                        assert {q["size"] for q in excluded if q["level"]==j and q["threshold"]==threshold}==set(range(1,p.B+1))
                    else:
                        assert any(q["probe"]==dict(level=j,value=threshold,relation=">=" if g.maximum else "<=") for q in excluded)
                    counts["strictExclusionLevels"]+=1
    assert d["status"]==result["status"] and d["objective"]==result["objective"]
    if result["status"]=="OPTIMAL":
        assert verify(p,k,result)

folders=list(sorted(p for p in (run/"blackbox").iterdir() if p.is_dir()))
assert len(folders)==241
for pattern,num in [("case-*/*/result.json",144),("profiles/*/*/result.json",44)]:
    cases=list((run/"project").glob(pattern))
    assert len(cases)==num,len(cases)
    folders+=[p.parent for p in cases]
folders.append(run/"omitted")
for f in folders:
    try:
        inspect(f)
    except Exception:
        print(f,file=sys.stderr)
        raise
print(json.dumps(counts,indent=2))
