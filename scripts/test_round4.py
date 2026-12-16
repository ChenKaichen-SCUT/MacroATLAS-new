"""Additional constrained source checks. No production imports."""
from pathlib import Path
import json
import tempfile
import unittest

from verify_source_certificate import Source, Reject, closure, evidence


class IndependentSource(unittest.TestCase):
    def parse(self,body,ops="F,G,->,U",pos="1::0",B=3,**items):
        with tempfile.TemporaryDirectory() as tmp:
            request=Path(tmp)/"r.json"
            request.write_bytes(json.dumps(dict(schema=1,trace="source",B=B,**items)).encode())
            b=("\r\n---\r\n".join((pos,"0::0",ops,f"[{B-1}]","","fact { "+body+" }"))).encode()
            return Source(request,b)

    def test_unicode(self):
        s=self.parse("/* 条件 🛰 */ root in F")
        i=s.words.index("root")
        self.assertEqual(s.spans[i][4]-s.spans[i][2],1)
        self.assertEqual(s.spans[i][1]-s.spans[i][0],4)

    def test_loop(self):
        self.assertEqual(self.parse("root in G",pos="1;0::2").samples[0][1],1)
        with self.assertRaises(Reject):
            self.parse("root in G",pos="1;0::3")

    def test_no_proof(self):
        s=self.parse("all v: childrenAndSelfOf[root.l] | root in G")
        with self.assertRaises(Reject):
            closure(s,[])
        self.assertTrue(s.evaluate([["x0"]],{})[0])
        self.assertFalse(s.evaluate([["x0"],["F",0]],{})[0])

    def test_right_hole(self):
        s=self.parse("all v: childrenAndSelfOf[root.l.l]+childrenAndSelfOf[root.l.r.l] | "
                     "v in (Literal+Neg+And+Or+Imply)",ops="!,&,|,F,G,->",B=5)
        g=[["x0"],["G",0],["F",1],["Imply",0,2],["G",3]]
        self.assertFalse(s.evaluate(g,{})[0])
        self.assertTrue(s.evaluate([["x0"],["F",0],["Imply",0,1],["G",2]],{})[0])

    def test_natural(self):
        s=self.parse("all m: childrenAndSelfOf[root.l] | #(F & childrenAndSelfOf[root]) >= "+"9"*6000)
        self.assertIs(evidence(s)[0][-1],False)
        self.assertTrue(s.evaluate([["x0"]],{})[0])

    def test_repeated_ports(self):
        s=self.parse("root in Until",optional={"Until0":"Until"},
                     objectives=[dict(kind="retain-pairs",items=[["Until0","x0"]]),
                                 dict(kind="retain-ports",items=[["Until0","L","x0"],["Until0","R","x0"]]),
                                 dict(kind="min-size")])
        g=[["x0"],["Until",0,0]]
        self.assertEqual(s.evaluate(g,{"Until0":1}),(True,True,[1,2,2],1))
        self.assertEqual(s.evaluate(g,{})[2],[0,0,2])

    def test_bindings(self):
        s=self.parse("all a: F | root in F all a: G | root in G")
        a,b=evidence(s)
        self.assertNotEqual(a[1],b[1])
        self.assertFalse(s.evaluate([["x0"],["G",0],["F",1]],{})[0])

    def test_ill_typed(self):
        for term in ("root in X","root in G &&","all root: G | root in G","root in G or root in F"):
            with self.subTest(term=term),self.assertRaises(Reject):
                self.parse(term)
