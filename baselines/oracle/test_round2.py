"""Real Z3 frames, failed decodes and deterministic outer process loss."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from time import monotonic
import unittest
from unittest.mock import patch

from extensions import Fixed, Session, solve
from extension_spec import Spec, Unsupported
from extension_verify import verify
from rq1_exact_smt import BINARY
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import solve_extensions as adapter


class RoundTwo(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.base=Path(t.name)
        self.req=self.base/"request.json"
        self.make("root in Until")

    def make(self,body):
        self.req.write_text(json.dumps(dict(schema=1,B=3,trace="input.trace")))
        (self.base/"input.trace").write_text("1::0\n---\n0::0\n---\n!,F,U\n---\n[2]\n---\n\n---\nfact { "+body+" }")

    def preserve(self):
        if os.environ.get("ROUND2_FAULTS"):
            shutil.copytree(self.base,Path(os.environ["ROUND2_FAULTS"])/self._testMethodName)

    def test_lexical_scope_and_fail_closed(self):
        for v in ("t","x999","F0","v"):
            self.make(f"all {v}: Neg | (({v}.l in Literal) /* }} */ && root in F) // \n")
            self.assertEqual(Spec(self.req).rules,[("nnf",),("when","Neg","root_kind","F")])
        for rhs,exc in [("n.l in F",Unsupported),("root in G",ValueError),("root in F and",ValueError),
                        ("n.r in Literal",ValueError),("n.l in x88",ValueError)]:
            self.make("all n: Neg | n.l in Literal and "+rhs)
            with self.assertRaisesRegex(exc,"offset"):
                Spec(self.req)

    def test_incremental_shrink_after_growth(self):
        p=Spec(self.req)
        cache=Session("incremental")
        for i,b in enumerate((0,2,1,0,2)):
            r=Fixed(p,b,self.base/f"reuse{i}",monotonic()+60,cache).solve()
            f=Fixed(p,b,self.base/f"fresh{i}",monotonic()+60).solve()
            self.assertEqual((r["status"],r["objective"]),(f["status"],f["objective"]))
            self.assertEqual(r["objective"],[2] if b else None)
            if b:
                self.assertTrue(verify(p,b,r))
            self.assertEqual(cache.pushes,cache.pops)
            self.assertTrue(all(e.solver.num_scopes()==0 for e in cache.cache.values()))
        self.assertGreater(cache.hits,0)
        self.assertEqual(cache.instances,3)
        (self.base/"sessions.json").write_text(json.dumps(cache.stats()))
        self.preserve()

    def test_failures(self):
        p=Spec(self.req)
        for fault in ("before_pop","before_dispatch","before_decode","before_lock"):
            def inject(stage):
                if stage==fault:
                    raise RuntimeError(stage)
            session=Session("incremental",inject)
            out=self.base/fault
            out.mkdir()
            r=solve(p,"adaptive",None,out,monotonic()+60,session)
            self.assertEqual(r["status"],"VERIFICATION_FAILED" if fault=="before_decode" else "ERROR")
            self.assertFalse(r["verified"])
            self.assertTrue(all(r[k] is None for k in ("certificate","objective","dag")))
            self.assertEqual(session.pops,session.pushes)
            rows=[json.loads(s) for f in sorted(out.glob("*/queries.jsonl")) for s in f.read_text().splitlines()]
            self.assertEqual([q["callId"] for q in rows],list(range(1,session.calls+1)))
            self.assertEqual(len(rows),r["totalSolverCalls"])
            if fault=="before_decode":
                self.assertEqual(rows[-1]["backendStatus"],"SAT")
            if fault=="before_dispatch":
                self.assertEqual(session.calls,0)
            (out/"result.json").write_text(json.dumps(r))
        self.preserve()

    def test_forced_timeout_and_recovery(self):
        # Kill an actual child after its barrier. Replay the real first RETURN
        # plus an unfinished START and partial final write in the dying process.
        p=Spec(self.req)
        d=self.base/"pre"
        Fixed(p,0,d,monotonic()+60).solve()
        first=(d/"events.jsonl").read_text().splitlines()[:3]
        out=self.base/"loss"
        def blocked(cmd,**kw):
            path=out/"round-0"
            path.mkdir()
            script=("import pathlib,time,sys\n"
                    "pathlib.Path(sys.argv[1]).write_text(sys.argv[2])\n"
                    "print('ready',flush=True)\ntime.sleep(300)")
            with subprocess.Popen([sys.executable,"-c",script,str(path/"events.jsonl"),
                                  "\n".join(first)+"\n{"],stdout=subprocess.PIPE) as child:
                try:
                    self.assertEqual(child.stdout.readline(),b"ready\n")
                finally:
                    child.kill()
                    child.wait()
            raise subprocess.TimeoutExpired(cmd,kw["timeout"])
        with patch.object(adapter.subprocess,"run",blocked),patch.object(sys,"argv",
                ["adapter","--request",str(self.req),"--engine","smt","--output",str(out)]):
            self.assertEqual(adapter.main(),1)
        result=json.loads((out/"result.json").read_bytes())
        self.assertEqual(result["status"],"TIMEOUT")
        self.assertFalse(result["metricsComplete"] or result["verified"])
        self.assertIsNone(result["totalSolverCalls"])
        self.assertEqual(result["knownSolverCalls"],1)
        self.assertEqual(result["progress"][0]["dispatched"],2)
        self.assertIsNone(adapter.aggregate(result))
        self.assertIsNone(result["certificate"])
        self.assertEqual(solve(Spec(self.req),"full",None,self.base,monotonic()+60,
                               Session("incremental"))["objective"],[2])
        self.preserve()


if __name__=="__main__":
    unittest.main()
