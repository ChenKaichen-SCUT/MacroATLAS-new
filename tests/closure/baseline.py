"""One registered historical invocation, in an exported d02bd78 tree only."""
from pathlib import Path
import sys, json, hashlib, subprocess, shutil
ROOT=Path(__file__).resolve().parents[2]
base=json.loads((ROOT/"artifacts/closure/baseline.json").read_text())
sha=lambda b:hashlib.sha256(b).hexdigest()

def baseline(old,kit,out):
    assert __debug__ and not out.exists() and old.resolve()!=ROOT
    req=kit/"examples/D01.trace"
    assert not req.is_symlink() and req.absolute()==req.resolve()
    assert sha(req.read_bytes())==base["kit"]["examples/D01.trace"]
    for k,h in base["sha256"].items():
        if k.startswith(("method/release","scripts/","lib/","method/src/main")):
            assert sha((old/k).read_bytes())==h,k
    out.mkdir()
    def call(name,*cmd):
        with (out/(name+".txt")).open("xb") as f:
            print(*cmd,flush=True)
            rc=subprocess.run(cmd,cwd=old,stdout=f,stderr=subprocess.STDOUT,timeout=120 if name=="build" else 40).returncode
            assert rc==0,(name,rc)
    call("build","sh","scripts/build.sh")
    run=out/"run"
    command=["python3","-B","scripts/solve_extensions.py","--request",str(req),"--output",str(run),"--timeout-ms","30000"]
    row=dict(stage="G2",candidate=base["head"],task="D01",source="kit",sha256=sha(req.read_bytes()),command=command)
    log=out/"registration.json"
    log.write_text(json.dumps(row))
    call("dispatch",*command)
    def verify(name,d):
        call(name,"python3","-I","-B","scripts/verify_source_certificate.py","--request",str(req),
             "--run",str(d),"--timeout-ms","30000","--exhaustive")
    verify("original",run)
    r=json.loads((run/"result.json").read_bytes())
    assert r["status"]=="OPTIMAL" and r["objective"]==[2]
    row.update(requestHash=r["requestHash"],steps=r["steps"],actualCalls=r["actualCalls"],status=r["status"],cold=0)
    dst=out/"mutation"
    shutil.copytree(run,dst)
    ev=json.loads((run/"events.jsonl").read_bytes().splitlines()[-1])
    row.update(originalCleanup=r["cleanupNs"],lastReturn=ev["atNs"],elapsed=r["elapsedNs"])
    r["cleanupNs"]=r["elapsedNs"]-ev["atNs"]+1
    row.update(newCleanup=r["cleanupNs"])
    assert sum(r[k] for k in "buildNs cnfNs loadNs appendNs solveNs transportNs verifyNs inferenceNs cleanupNs".split())<=r["elapsedNs"]
    def write(name,obj):
        (dst/name).write_text(json.dumps(obj,sort_keys=True,separators=(",",":"))+"\n")
    write("result.json",r)
    write("end.json",json.loads((run/"end.json").read_bytes())|dict(resultHash=sha((dst/"result.json").read_bytes())))
    verify("mutant",dst)
    log.write_text(json.dumps(row|dict(baselineAcceptedImpossibleCleanup=True)))
    print("baseline accepted impossible cleanup",row["newCleanup"],"old asks",r["actualCalls"])

if __name__=="__main__":
    baseline(*(Path(k).absolute() for k in sys.argv[1:]))
