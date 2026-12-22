"""External process, external byte binding and independent check for each fixture."""
import subprocess
import sys
import json
from pathlib import Path
from audit5 import certificate
from truth import graph_sets


def test(task,run,small=True,deadline=30000):
    args=[sys.executable,"-B","scripts/solve_extensions.py","--request",task,
          "--output",run,"--timeout-ms",str(deadline)]
    subprocess.run(args,check=True,timeout=60)
    proof=certificate.verify(task,run,timeout_ms=deadline,exhaustive=small)
    print(task.name,proof,flush=True)
    return json.loads((run/"result.json").read_bytes())


def suite(kit,out):
    for name,task,_,row,_,_ in graph_sets(kit):
        r=test(task,out/name)
        full=row["prefixM"][-1]
        assert (r["gains"],r["objective"])==(full["gains"],full["objective"])
        assert r["status"]==("UNSAT" if full["gains"] is None else "OPTIMAL")


if __name__=="__main__": suite(*map(Path,sys.argv[1:]))
