"""Verify packaged transcripts without subprocesses or learning.
Optionally re-enumerate only the synthetic micro domains.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import json
import csv
import io
import sys
import statistics
import zipfile

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"research/bounds"))
from replay import review,model,certificate,require
P=ROOT/"artifacts/bounds"


def tables(report):
    a,b,c=[],[],[]
    groups=[]
    for k in [v["id"] for v in model.read(ROOT/"spec/single/study/plan.json")]:
        r=report[k]
        m,s,t=(r[x] for x in "MSA")
        f=r["domain"]
        q=r["mechanism"]
        a.append(dict(id=k,group=k[0],M=m["status"],M_check=m["proofLevel"],M_seconds=m["wall"],
                      A=t["status"],A_check=t.get("verification","NA"),A_seconds=t["wall"],
                      A_internal_seconds=t.get("internal","NA"),A_formula=t.get("formula","NA")))
        b.append(dict(id=k,n=f["n"],s=f["s"],effective=f["effective"],label_caps=json.dumps(f["caps"],sort_keys=True),
             semantics="aligned" if f["matched"] else "UNVERIFIED-successor",
             M=m["status"],M_verified=m["objective"],S=s["status"],S_graph=s.get("verifiedGraph","NA"),
             S_verified=s.get("objective","NA"),agree=m["objective"]==s["objective"] if "objective" in s else "NA",
             M_seconds=m["wall"],S_seconds=s["wall"],S_internal_ns=s.get("internalNs","NA"),ratio=r["ratio"] or "NA"))
        c.append(dict(id=k,C=f["C"],**dict(sorted(r["lower"].items())),prefixes=[z["m"] for z in q["steps"]],
             callsByPrefix=[z["calls"] for z in q["steps"]],**{name:q[name] for name in
                  (*certificate.COUNTS,*certificate.CLOCKS,"inferenceNs","cleanupNs","firstVerifiedNs","proofNs",
                   "alloyRenderCalls","alloyParseCalls","kodkodTranslateCalls")},
             largestPhase=max(certificate.CLOCKS+("inferenceNs","cleanupNs"),key=q.get),
             stop=q["certificate"]["reason"]))
    for category in "CU":
        data=[d for k,d in report.items() if k.startswith(category)]
        ratios=[d["ratio"] for d in data if d["ratio"] is not None]
        group=dict(group=category,n=len(data))
        for key in "MAS":
            ok=sum(d[key]["status"] in ("OPTIMAL","UNSAT","SAT") for d in data)
            timeout=sum(d[key]["status"]=="TIMEOUT" for d in data)
            group[key+"_completed"]=ok
            group[key+"_timeouts"]=timeout
            group[key+"_errors"]=len(data)-ok-timeout
        group.update(joint_M_S=sum(d["M"]["status"]=="OPTIMAL" and d["S"]["status"]=="SAT" for d in data),
                     matched=len(ratios),median_S_M=statistics.median(ratios) if ratios else "NA")
        groups.append(group)
    for name,data in zip(("A","B","C","groups"),(a,b,c,groups)):
        temp=io.StringIO()
        writer=csv.DictWriter(temp,fieldnames=list(data[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)
        yield name+".csv",temp.getvalue().encode()


def micro(d):
    # Paths in synthetic archives are fixed by the G5 driver.
    cases=ROOT/"tests/bounds/fixtures/reference/cases"
    sources=[]
    for folder in sorted((d/"micro").iterdir()):
        sources.append((folder/("test.json" if (folder/"test.json").exists() else "test.trace"),folder/"run"))
    for request in sorted(cases.glob("*.json")): sources.append((request,d/"small"/request.stem))
    for i in range(4): sources.append((cases/("late.trace" if i%2 else "late.json"),d/"entry"/f"call{i}"))
    for name in ("genuine","inherit","optional","static","unary","literal","sentinel"):
        file=("complex" if name=="genuine" else name)+(".json" if name=="optional" else ".trace")
        sources.append((d/"guards"/file,d/"guards"/name))
    cold=[]
    for i,(request,run) in enumerate(sources):
        def snapshot(call,pr,literals,sat):
            f=f"snapshots/{i}-{call}.dimacs"
            cold.append(("SAT " if sat else "UNSAT ")+f)
            rows=list(model.clauses(pr.c))+[(v,) for v in literals]
            dimacs=f"p cnf {len(pr.c.defs)-1} {len(rows)}\n"+"".join(
                " ".join(map(str,r))+" 0\n" for r in rows)
            require((d/f).read_bytes()==dimacs.encode(),f)
        certificate.verify(request,run,timeout_ms=30000,exhaustive=run.name!="sentinel",snapshots=snapshot)
    require(cold==(d/"snapshots/checks.txt").read_text().splitlines(),"snapshot inventory")
    require(cold==[x for x in (d/"validation/cold.txt").read_text().splitlines() if x.startswith(("SAT ","UNSAT "))],"cold log")
    print(len(sources),"synthetic certificates and",len(cold),"snapshots matched")


def unpack(path,d):
    with zipfile.ZipFile(path) as z:
        require(len(z.namelist())==len(set(z.namelist())),"multiple definitions")
        for name in z.namelist():
            require((d/name).resolve().is_relative_to(d.resolve()),"archive member")
        z.extractall(d)


def main():
    require(sys.argv[1:] in ([],["--micro"]),"only --micro is optional")
    expected=model.read(P/"sha256.json")
    for key,value in expected.items(): require(sha256((P/key).read_bytes()).hexdigest()==value,key)
    with TemporaryDirectory() as tmp:
        d=Path(tmp)
        unpack(P/"registered.zip",d)
        r=review(d/"registered")
        model.same(r,model.read(P/"study/audit.json"),"study checks")
        for name,data in tables(r):
            require(data==(P/name).read_bytes(),name)
        print("24 registrations, 8 M certificates, PL2, original outputs and tables matched")
        if "--micro" in sys.argv:
            unpack(P/"synthetic.zip",d)
            micro(d/"synthetic")


if __name__=="__main__": main()
