"""Collect every verified synthetic ASK including the migrated tests.
In an offline directory perform a fresh SAT4J solve for each reconstructed CNF.
"""
from audit5 import certificate, model
from pathlib import Path
import json
import sys


def sources(out):
    for folder in sorted((out/"micro").iterdir()):
        yield folder/("test.json" if (folder/"test.json").exists() else "test.trace"),folder/"run",True
    kit=Path("tests/bounds/fixtures/reference/cases").resolve()
    for req in sorted(kit.glob("*.json")):
        yield req,out/"small"/req.stem,True
    for i in range(4):
        yield kit/("late.trace" if i%2 else "late.json"),out/"entry"/f"call{i}",True
    for run in ["genuine","inherit","optional","static","unary","literal","sentinel"]:
        d=out/"guards"
        yield d/(("complex" if run=="genuine" else run)+(".json" if run=="optional" else ".trace")),d/run,run!="sentinel"


def submitted(out,names):
    """Closure offline replay. Re-read disk bytes, with no new solver process."""
    import subprocess
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as tmp:
        plan=Path(tmp)/"input.json"
        report=Path(tmp)/"result.json"
        plan.write_text(json.dumps({n:[str(out/"requests"/(n+".trace")),str(out/"runs"/n)] for n in names}))
        subprocess.run([sys.executable,"-I","-B","tests/closure/independent.py",str(plan),str(report)],check=True)
        return json.loads(report.read_bytes())


def main(out):
    path=out/"snapshots"
    path.mkdir()
    manifest=[]
    for i,(task,run,small) in enumerate(sources(out)):
        def record(call,pr,assumptions,sat):
            f=path/f"{i}-{call}.dimacs"
            rows=list(model.clauses(pr.c))+[(x,) for x in assumptions]
            data=f"p cnf {len(pr.c.defs)-1} {len(rows)}\n"
            f.write_text(data+"".join(" ".join(map(str,row))+" 0\n" for row in rows))
            manifest.append(("SAT " if sat else "UNSAT ")+str(f.relative_to(out)))
        v=certificate.verify(task,run,timeout_ms=30000,exhaustive=small,snapshots=record)
        print(i,run.relative_to(out),v)
    (path/"checks.txt").write_text("\n".join(manifest)+"\n")
    print(i+1,"accepted bundles",len(manifest),"cold decisions")


if __name__=="__main__": main(Path(sys.argv[1]))
