"""Validation driver. A missing outcome or nonzero command aborts the test."""
from pathlib import Path
import sys,subprocess,hashlib,json
from challenge import create,large
from retention_oracle import audit
from independent import read,raw,rows,external,universe,S

ROOT=Path(__file__).resolve().parents[2]
def main(folder,revision=None):
    folder=Path(folder).resolve()
    jobs=create(folder/"requests",revision)
    if not revision:jobs["wrap"]=(large(folder/"requests"),False)
    (folder/"runs").mkdir()
    result={}
    for name,(req,project) in jobs.items():
        print(name,flush=True)
        run=folder/"runs"/name
        commands=[]
        for entry,option,tail in [
                ("solve_extensions","--output",[]),
                ("verify_source_certificate","--run",[] if name=="wrap" else ["--exhaustive"])]:
            cmd=[sys.executable,"-I","-B",str(ROOT/"scripts"/(entry+".py")),"--request",str(req),
                 option,str(run),"--timeout-ms","60000",*tail]
            proc=subprocess.run(cmd,stdout=subprocess.PIPE)
            print(proc.stdout.decode()[:180],flush=True)
            commands.append([entry,proc.returncode])
            proc.check_returncode()
        item=read(run/"result.json")
        record=dict(status=item["status"],gains=item["gains"],commands=commands,request=hashlib.sha256(req.read_bytes()).hexdigest(),
                    transfers=[s["transfer"] for s in item["steps"] if s["transfer"]],
                    trace=[[x["action"],x["status"],x["region"],x["checkedNs"]] for f in sorted(run.glob("step-*/queries.jsonl")) for x in rows(f)])
        if name=="wrap":
            assert item["gains"]==[16,-16]
        else:
            record.update(audit(req,run,project))
        result[name]=record
        (folder/"audit.json").write_bytes(raw(result))
    assert not any(x.startswith("release") or x.startswith("audit5.") and x!="audit5.source" for x in sys.modules)
if __name__=="__main__":main(*sys.argv[1:])
