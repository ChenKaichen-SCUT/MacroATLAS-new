"""Request isolation, scoped source diagnostics and zero-dispatch experiment guards."""
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch
import hashlib
import json
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"baselines/oracle"),str(ROOT/"scripts")]
from extension_spec import Spec, Domain, Unsupported
from extensions import Session, Fixed
from time import monotonic
import run_experiments as driver


class ScopedTests(TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)

    def request(self,formula):
        p=self.folder/"one.json"
        p.write_text(json.dumps(dict(schema=1,B=3,trace="one.trace")))
        p.with_suffix(".trace").write_text("1::0\n---\n0::0\n---\n!,X,G,F,&,|,U,->\n---\n[2]\n---\n\n---\nfact { "+formula+" }")
        return Spec(p)

    def test_scope_and_request_ownership(self):
        p=self.request("all t: F | root in X")
        self.assertEqual(p.rules,[("when",Domain.EVENTUALLY,"root_kind","X")])
        s=Session("incremental")
        Fixed(p,0,self.folder/"first",monotonic()+60,s).solve()
        for d in ["Neg","X","Until","Or","DAGNode - Literal"]:
            q=self.request(f"all t: {d} | root in X")
            with self.assertRaisesRegex(ValueError,"foreign"):
                s.acquire(Fixed(q,0,self.folder/d,monotonic()+60,s),1)
        q=self.request("(all i: Literal | root in G) and (all i: F | root in X)")
        self.assertEqual(q.rules,[("root_kind","G"),("when",Domain.EVENTUALLY,"root_kind","X")])
        self.assertNotEqual(*[r["scope"]["binderId"] for r in q.origins])

    def test_reject_capture_partial_profiles_and_nonclosed_tests(self):
        for f in ["all root: G | root in X","all F: F | root in F","all t:G | all q:Neg | q.l in Literal",
                  "all t: Neg | t.l in F","all v: And | no childrenOf[v] & Or",
                  "all t: F | root in G root.l in Imply root.l.r in F",
                  "all a: DAGNode | a in (Literal + Neg + And + Or)"]:
            with self.subTest(f=f),self.assertRaises(Unsupported):
                self.request(f)

    def test_experiment_dispatch_guards(self):
        root=self.folder
        name="case.trace"
        file=root/name
        valid="1::0\n---\n0::0\n---\n!,F\n---\n[1]\n---\n\n---\nfact { root in F }"
        digest=lambda:hashlib.sha256(file.read_bytes()).hexdigest()
        file.write_text(valid)
        row=dict(task=name,family="fixture",category="required",B="2",original_sha256=digest())
        approved={name:row}
        fake=Mock()
        self.assertEqual([row],driver.plan([row],approved,root))
        for modified in [dict(row,category="plain"),dict(row,task="../case.trace"),dict(row,task="missing.trace"),
                         dict(row,original_sha256="0"*64),dict(row,B="3")]:
            with self.assertRaises(ValueError):
                driver.plan([row,modified],approved,root,dispatch=fake)
        for replacement in ["","// fact { root in F }","fact { }","fact { root in G }","fact { some F }"]:
            file.write_text(valid.replace("fact { root in F }",replacement))
            with self.assertRaises(ValueError):
                driver.plan([row],approved,root,dispatch=fake)
            changed=dict(row,original_sha256=digest())
            with self.assertRaises(ValueError):
                driver.plan([changed],{name:changed},root,dispatch=fake)
        fake.assert_not_called()
        file.write_text(valid)
        driver.plan([row],approved,root,dispatch=fake)
        fake.assert_called_once_with(row)
        with patch.object(driver,"execute",side_effect=AssertionError("unexpected dispatch")):
            args=SimpleNamespace(suite="original",task=None,limit=None,output=str(root/"plan"))
            driver.main(args)
            self.assertEqual(json.loads((root/"plan/plan.json").read_bytes())["dispatched"],0)
