"""Recheck only recorded R6 evidence. No solver or original input access."""
import csv
from collections import Counter
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
from audit5.certificate import verify

if not __debug__: raise RuntimeError("enable assertions")
out=Path(sys.argv[1])
kit=Path(sys.argv[2])
d=out/"small"
records=json.loads((d/"checked.json").read_bytes())
original={
    "protected-narrow":"Anchor.trace","protected-enhanced":"Anchor.trace","none":"None.trace",
    "improve-delta":"improve.trace","inherit-delta":"inherit.trace","scope":"Scope.trace",
    "fixed":"Fixed.trace","any":"Four.trace","impossible":"Siblings.trace","x":"Later.trace",
    "alias-delta":"Binding.json"
}
external={"choice-smt":"ChoiceJson.json","until-smt":"UntilMixed.trace","paper":"E0.json"}
assert records.keys()==original.keys()|external.keys()
calls=models=replayed=0
for key,prior in records.items():
    f=d/"inputs"/original[key] if key in original else kit/"cases"/external[key]
    options=json.loads((d/"inputs"/(key+".options.json")).read_bytes())
    a=verify(f,d/key,True,config=options,timeout_ms=120000)
    assert prior["status"]==a["status"] and prior["objective"]==json.loads((d/key/"result.json").read_bytes())["objective"]
    r=prior["audit"]
    assert a==dict(r,replayed=0) and r["replayed"]==r["models"]
    assert a["proofLevel"]=="source-enumerated" and a["verificationScope"]=="external-invocation"
    calls+=a["calls"]
    models+=a["models"]
    replayed+=r["replayed"]
print("R6 supplemental directories",len(records),"calls",calls,"models",models,
      "prior replays",replayed,"current offline replays",0)
log=(out/"combined.txt").read_text().splitlines()
assert log[-1]=="Deviations from repaired target []"
assert sum(s.endswith(" PASS") for s in log)==27
assert any("CrossRequest" in s and "direct envelope mismatch" in s and "True" in s for s in log)
first=log.index("case,mode,setting,width,raw,first,remaining,blockInputs,inputs,firstModelBytes,calls,cost,formula,private,check")
summary=list(csv.DictReader(log[first:first+10]))
rows=[json.loads(line) for line in (out/"decisions.jsonl").read_bytes().splitlines()]
assert len(rows)==27
widths=(out/"local.txt").read_text().split("case,width,timeCircuit",1)[1]
raw=list(csv.DictReader(io.StringIO("case,width,timeCircuit"+widths)))
assert len(raw)==18
for row in summary:
    seq=[x for x in rows if x["case"]==row["case"] and x["setting"]==row["setting"]]
    assert row["cost"]=="3" and row["check"]=="source-enumerated"
    assert [v["call"] for v in seq]==[1,2,3] and all((v["status"]=="SAT")==(v["regions"] is not None) for v in seq)
    for k,v in {"bytes":"firstModelBytes","raw":"raw","first":"first","remaining":"remaining",
                "inputs":"inputs","unaryInputs":"blockInputs","width":"width"}.items():
        assert seq[0]["layout"][k]==int(row[v])
    if row["setting"]=="both":
        for w in raw:
            if w["case"]==row["case"] and w["width"]=="3":
                assert w["sha256"]==seq[0]["modelHash"]
print("27 targeted outcomes, direct binding rejection, 9 runs, 27 layouts, 18 fixed-width constructions")
coverage=(out/"coverage.csv").read_bytes()
assert coverage==(kit/"results/coverage.csv").read_bytes()
cases=list(csv.DictReader(io.StringIO(coverage.decode())))
assert len(cases)==len({z["task"] for z in cases})==138
def merged(a,b):
    return sum(int(z[a])>int(z[b]) for z in cases)
stats=(merged("raw","first"),merged("first","sample"),
       sum(int(z["first"])>int(z["sample"])==int(z["all8"]) for z in cases),
       merged("all8","sample"),sum(z["hasMulti"]=="True" for z in cases),
       sum(z["hasAlternative"]=="True" for z in cases),sum(z["robotPlusOne"]!="-" for z in cases))
assert stats==(60,36,16,20,25,0,20)
print("static saved rows",len(cases),"L1 L2 global-only sample-specific multi alternative dominated-pairs",*stats)
print("coverage SHA256",sha256(coverage).hexdigest())
