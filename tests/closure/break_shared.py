"""Inject into the actual shared builder only in this process. No dispatch."""
from pathlib import Path
import sys,json
from release import encoding,frontend,domain
from audit5 import model

def inject(req,out):
    p=frontend.load(req)[2]
    a=domain.allocate(p)
    original=encoding.temporal
    def lost(c,p,v,w):
        original(c,p,v,w)
        c.add("mutation: forbid F",-c.any(v["F"].values()))
    encoding.temporal=lost
    try:
        pr=encoding.construct(p,a,a["effective"])
        audit=model.construct(p,a,a["effective"])
        b,count=pr.c.cnf(1)
        assert model.encoded(audit.c)==(b,count)
        (out/(req.stem+".cnf")).write_bytes(b)
        (out/(req.stem+".json")).write_text(json.dumps(dict(high=len(pr.c.defs)-1,count=count,oldRebuildEqual=True)))
    finally:encoding.temporal=original

if __name__=="__main__":
    kit,out=map(Path,sys.argv[1:])
    out.mkdir()
    for file in ("V01","V02"):inject(kit/"examples"/(file+".trace"),out)
