"""Deliberate failures only, never used for performance or answer generation."""
from pathlib import Path
from unittest.mock import patch
import os,sys,json,subprocess
from batch import options,save
from audit5.certificate import verify
from audit5.source import Invalid
from release import search
from release.gates import Circuit


class Worker:
    def __init__(self,mode):
        self.mode=mode
        self.calls=0
    def execute(self,file,deadline):
        self.calls+=1
        if self.mode=="ERROR": raise IOError("broken pipe")
        if self.mode=="BAD":return dict(status="UNSAT")
        return dict(status=self.mode)


def run(kit,root):
    root.mkdir()
    request=kit/"cases/late.json"
    o=options()
    for tag,status in [("CAPACITY","CAPACITY"),("TIMEOUT","TIMEOUT"),("UNKNOWN","UNKNOWN"),
                       ("ERROR","BACKEND_ERROR"),("BAD","INVALID_MODEL")]:
        w=Worker(tag)
        dest=root/tag
        env={"MACROATLAS_PORT_BITS":"0"} if tag=="CAPACITY" else {}
        with patch.dict(os.environ,env):
            r=search.solve(request,dest,o,120000,w)
            assert r["status"]==status and r["certificate"] is None and r["proofLevel"]=="none"
            assert w.calls==r["actualCalls"]==r["lastRoundCalls"]==int(tag!="CAPACITY")
            assert not r["completedCalls"]
            if w.calls:
                assert [json.loads(x)["event"] for x in (dest/"events.jsonl").read_text().splitlines()]==["START","FAILURE"]
            else:assert r["attempt"]["preflight"]["m"]==1
            for claim,spoof in [(status,False),("UNSAT",False),("OPTIMAL",False),("UNSAT",True),("OPTIMAL",True)]:
                fake=dict(r,status=claim)
                if spoof: fake["proofLevel"]="pending-independent-check"
                save(dest/"result.json",fake)
                try:verify(request,dest,config=o,timeout_ms=120000)
                except Invalid as e:
                    assert ("incomplete "+status if claim==status else "scope fields" if spoof else "source proof label") in str(e),(claim,str(e))
                    print(tag,claim,"rejected",e)
                else:raise AssertionError("accepted incomplete result")
            save(dest/"result.json",r)
    for name in ("tiny","smt","atlas-b"):
        try:search.validate(options(engine=name))
        except ValueError as ex:assert "materialization" in str(ex)
        else:raise AssertionError(name)
    for args in [[],["--semantics=atlas-release","--engine=tiny"],
            ["--semantics=atlas-release","--materialization=full"]]:
        bad=subprocess.run([sys.executable,"-B","scripts/solve_extensions.py","--request",str(request),
                            "--materialization","progressive","--output",str(root/"invalid"),*args],capture_output=True)
        assert bad.returncode==2 and not (root/"invalid").exists()
    c=Circuit()
    for n in (0,1,16,32):
        for k in (-10,0,1,15,16,17,40):
            assert c.at_least([1]*n,k)==(1 if n>=k else -1)
    assert c.count4([1]*16)==[-1]*4
    print("refused routes, negative/empty/large thresholds, 16 wraps only at source")


if __name__=="__main__":run(Path(sys.argv[1]),Path(sys.argv[2]))
