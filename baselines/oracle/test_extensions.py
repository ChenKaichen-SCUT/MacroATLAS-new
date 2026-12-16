"""Tests of the independent parser, objective decisions and concrete DAG checker."""
import csv
import json
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
import unittest
from unittest.mock import patch

import z3

from extension_spec import Spec, Unsupported, CMP, OP
from extension_verify import verify
from extensions import Fixed, Incomplete, solve

ROOT = Path(__file__).resolve().parents[2]
SIZE = {"kind":"min-size"}


class Extensions(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)

    def spec(self, program="", alphabet="F,U", **extra):
        trace = self.dir/"example.trace"
        trace.write_text(f"1,1::0\n---\n0,0::0\n---\n{alphabet}\n---\n[2]\n---\n\n---\n{program}")
        req = self.dir/"request.json"
        req.write_text(json.dumps(dict({"schema":1,"B":4,"trace":trace.name},**extra)))
        return Spec(req)

    def test_frozen_manifest_both_alphabets(self):
        req = self.dir/"original.json"
        with (ROOT/"datasets/benchmark/manifest.csv").open() as f:
            tasks = list(csv.DictReader(f))
        self.assertEqual(len(tasks),623)
        for row in tasks:
            for suite, field in [("original","original_sha256"), ("benchmark","input_sha256")]:
                path = ROOT/"datasets"/suite/row["task"]
                req.write_text(json.dumps(dict(schema=1,B=int(row["B"]),trace=str(path))))
                spec = Spec(req)
                self.assertEqual(spec.task.source_sha256,row[field])
                self.assertEqual(spec.goals[-1].kind,"min-size")
                if suite=="benchmark":
                    self.assertNotIn("U",spec.task.operators)

    def test_arbitrary_decimal_thresholds_and_all_signatures(self):
        for op,token in OP.items():
            for relation,cmp in CMP.items():
                for n in (0,1,4,5,2**64):
                    p = self.spec(f"fact {{ #({op} & childrenAndSelfOf[root]) {relation} {n} }}",token)
                    for x in range(5):
                        self.assertEqual(cmp(x,n),cmp(x,p.rules[0][-1]))
        self.assertEqual(self.spec("fact { #(F & childrenAndSelfOf[root]) > "+"8"*5000+" }").rules[0][-1],5)

    def test_strict_protocol_and_all_references(self):
        for obj in [dict(B=4.0),dict(B=True),dict(extra=0),dict(schema=2),
                    dict(optional={"Until0":"G"}),dict(objectives=[]),dict(objectives=[SIZE,SIZE]),
                    dict(objectives=[{"kind":"max-count","op":"F"}]),
                    dict(objectives=[{"kind":"retain-pairs","items":[["Until0","x0"]]},SIZE]),
                    dict(optional={"F7":"F"},objectives=[{"kind":"retain-ports","items":[["F7","L","x1"]]},SIZE])]:
            with self.assertRaises(ValueError):
                self.spec(**obj)
        for text in ["fact { root in Until some n: F | n.l = x0 }",
                     "one sig F1 extends F {} fact { root=F1 F1.r=x0 }",
                     "fact { x2 in childrenOf[Until0] }","fact { root=Until0 }",
                     "fact { root in F and }","fact { all n: Neg | n.l in Literal }"]:
            with self.assertRaises(ValueError):
                self.spec(text)
        with self.assertRaises(Unsupported):
            self.spec("one sig F9 extends F {} fact { root in F }")
        with self.assertRaises(ValueError):
            self.spec("fact { root=F9 }",optional={"F9":"F"})
        with self.assertRaises(ValueError):
            self.spec("one sig F9 extends F {} fact { root=F9 maxsome[2] subDAG[root] & (F9->x0) }",objectives=[SIZE])
        req = self.dir/"duplicate.json"
        req.write_text('{"schema":1,"B":4,"B":4,"trace":"example.trace"}')
        with self.assertRaisesRegex(ValueError,"duplicate"):
            Spec(req)

    def test_permutation_and_ordered_roles(self):
        for op,tok in (("Until","U"),("Imply","->")):
            name = op+"32"
            spec = self.spec(f"fact{{ {name}.r=x0 root={name} }}\n"
                f"one sig {name} extends {op} {{}} fact {{ {name}.l = x1 }}",tok,
                objectives=[dict(kind="retain-ports",items=[[name,"L","x0"],[name,"R","x1"],[name,"L","x0"]]),
                            dict(kind="retain-pairs",items=[[name,"x0"],[name,"x1"],[name,"x1"]]),
                            dict(kind="retain-ports",items=[]),SIZE])
            # Implication at (false,false) is true. Use a distinguishing negative trace.
            trace = self.dir/"example.trace"
            trace.write_text(trace.read_text().replace("0,0::0","0,1::0"))
            spec = Spec(self.dir/"request.json")
            out = self.dir/op
            out.mkdir()
            result = solve(spec,"full",None,out,monotonic()+60)
            self.assertEqual(result["objective"],[0,2,0,3])
            self.assertTrue(verify(spec,3,result))
            for key in ("binding","edge","score","count","binary","hits"):
                bad = deepcopy(result)
                if key=="binding":
                    bad["bindings"][name]=0
                elif key=="edge":
                    bad["dag"][-1]["args"].reverse()
                elif key=="score":
                    bad["objective"][0]+=1
                elif key=="hits":
                    bad["hits"][0][0]["hit"]=True
                elif key=="count":
                    bad["counts"]={op:2,"x0":1,"x1":1}
                else:
                    bad["binaryUsed"]=0
                self.assertFalse(verify(spec,3,bad))

    def test_missing_optional_ap_and_duplicate_ports(self):
        p = self.spec("one sig Until8 extends Until {} fact { root=Until8 Until8.l=x0 Until8.r=x0 }",
            optional={"F12":"F"},objectives=[
                dict(kind="retain-ports",items=[["Until8","L","x0"],["Until8","R","x0"],["F12","C","x1"]]),
                dict(kind="retain-pairs",items=[["Until8","x0"],["Until8","x0"]]),SIZE])
        r = solve(p,"adaptive",None,self.dir,monotonic()+60)
        self.assertEqual(r["objective"],[2,1,2])
        self.assertEqual(r["bindings"],{"Until8":1})
        self.assertTrue(verify(p,1,r))

    def test_unknown_during_high_priority_exclusion_and_decode_failure(self):
        p = self.spec("fact { root in F }", objectives=[dict(kind="max-count",op="F"),SIZE])
        real = z3.Solver.check
        calls = []
        def fail_second(solver,*args):
            calls.append(1)
            return z3.unknown if len(calls)==2 else real(solver,*args)
        with patch.object(z3.Solver,"check",fail_second), self.assertRaises(Incomplete) as err:
            Fixed(p,1,self.dir/"unknown",monotonic()+60).solve()
        self.assertEqual(err.exception.status,"UNKNOWN")
        self.assertEqual(len(calls),2)
        with patch("extensions.verify",return_value=False), self.assertRaises(Incomplete) as err:
            Fixed(p,1,self.dir/"bad",monotonic()+60).solve()
        self.assertEqual(err.exception.status,"VERIFICATION_FAILED")
        with self.assertRaises(Incomplete) as err:
            Fixed(p,1,self.dir/"timeout",monotonic()-1).solve()
        self.assertEqual(err.exception.status,"TIMEOUT")


if __name__=="__main__":
    unittest.main()
