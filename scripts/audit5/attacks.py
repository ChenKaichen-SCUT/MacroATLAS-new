"""Adversarial trials on copies only. Require rejection at the advertised layer."""
import hashlib
import json
import os
import re
import shutil
import time
from unittest.mock import patch
from .model import same,read
from .certificate import lines, verify
from .source import check
from release import search
from release.search import dump, config, solve, SMT, Alloy


def attack(out,pairs):
    out.mkdir()
    summary={}
    def reject(tag,key,edit,why):
        d=out/tag
        f,original,options=pairs[key]
        shutil.copytree(original,d)
        edit(d)
        try:
            verify(f,d,True,config=options)
        except ValueError as e:
            check(why in str(e),tag,str(e))
            summary[tag]=dict(run=original.name,reason=str(e))
            return
        raise ValueError(("forgery accepted",tag))
    def allfiles(item,d):
        patch={}
        def rewrite(p):
            s=p.read_text()
            for a,b in patch.items(): s=s.replace(a,b)
            p.write_bytes(s.encode())
        for p in [*d.rglob("*.als"),*d.rglob("*.smt2")]:
            text=p.read_text()
            if p.suffix==".als":
                condition={"consistent":"some Cell","false":"no Cell","existence":"some b2"}.get(item)
                changed=(text.replace("fact {\n","fact {\n  "+condition+"\n",1) if condition else
                         re.sub(r"\n  [^\n]+\n}\nrun",r"\n}\nrun",text))
            else:
                changed=(text.replace("(check-sat)","(assert "+dict(consistent="true",false="false",existence="b2").get(item,"")+")\n(check-sat)")
                         if item!="delete" else re.sub(r"\(assert [^\n]+\)\n","",text,count=1))
            check(text!=changed and changed,"test requires constraint")
            old=hashlib.sha256(p.read_bytes()).hexdigest()
            p.write_bytes(changed.encode())
            patch[old]=hashlib.sha256(p.read_bytes()).hexdigest()
        check(patch,"no models")
        for p in d.rglob("*.json*"): rewrite(p)
    for en in ("macro","atlas-b","smt"):
        for item in ("consistent","false","existence","delete"):
            reject(en+"-"+item,"M1-"+en,lambda d:allfiles(item,d),"complete decision correspondence")
    def meta(name,edit):
        def change(d):
            p=next(d.rglob(name))
            row=read(p)
            edit(row)
            dump(p,row)
        return change
    def at_term(key,value):
        return meta("goals.json",lambda r:r["terms"][0].update({key:value}))
    for k,x in [("nonempty",False),("priority",0),("aggregation","lex"),("evaluationDomain","reachable")]:
        reject("term-"+k,"M1-macro",at_term(k,x),"ranks and occurrences")
    reject("budget","B0-macro",meta("bounds.json",lambda x:x["allocation"].update(effective=9)),"scope and inference")
    reject("sample","S06-macro",meta("sample.json",lambda x:x[0].__setitem__(0,False)),"normalization")
    reject("position","unicode-macro",meta("source.json",lambda x:x["spans"][0].__setitem__(5,0)),"bindings and offsets")
    reject("representative","macro-macro",meta("representative-proof.json",
           lambda x:x["records"][-1].update(representative=[])),"representative proof")
    def every(edit):
        def change(d):
            def walk(x):
                if isinstance(x,dict):
                    edit(x)
                    for y in list(x.values()): walk(y)
                elif isinstance(x,list):
                    for y in x: walk(y)
            for name in ("result.json","queries.jsonl","events.jsonl"):
                for f in d.rglob(name):
                    xs=lines(f)
                    for x in xs: walk(x)
                    f.write_text("".join(json.dumps(x)+"\n" for x in xs))
        return change
    def graph(edit): return every(lambda v:edit(v) if "nodes" in v else None)
    reject("external","E1-macro",graph(lambda g:g["nodes"].pop()),"objects")
    reject("ports","S10-macro",graph(lambda g:g["nodes"][g["root"]][1].__setitem__(1,g["nodes"][g["root"]][1][0])),"actual ports")
    reject("inherit","improve-macro",every(lambda x:x.update(method="INHERIT") if x.get("method")=="IMPROVE" else None),"inheritance and locks")
    reject("truncate","improve-macro",meta("result.json",lambda x:x["scopes"][0]["rounds"].pop()),"truncated scope")
    reject("unknown","S01-smt",every(lambda x:x.update(status="UNKNOWN") if "assignment" in x else None),"decision status")
    reject("static","S01-macro",meta("result.json",lambda x:x["scopes"][0].update(rounds=[],certificate="STATIC_UNSAT")),"truncated scope")
    reject("old-stop","stop-macro",every(lambda x:x.update(optimistic=[-3]) if x.get("optimistic") else None),"unseen-domain")
    reject("lock","improve-macro",every(lambda x:x.update(locks=[99]) if x.get("kind")=="LEVEL" and x["locks"] else None),"exact lock")
    reject("threshold","M1-smt",every(lambda x:x.update(threshold=98) if x.get("kind")=="LEVEL" else None),"exact lock")
    reject("frames","M1-smt",every(lambda x:x.update(frames=[1,2,1]) if "frames" in x else None),"active stack")
    dump(out/"rejections.json",summary)
    return summary


def failure(out,request):
    """Use a real expired request, a Z3 resource limit and a broken Java worker.
    Additional fault injection tests are explicitly tagged."""
    import z3
    out.mkdir()
    records={}
    def try_run(name,status,engine="macro",worker=None):
        d=out/name
        r=solve(request,d,config(engine,"full",smtSession="incremental" if engine=="smt" else None),worker=worker)
        same(r["status"],status,name)
        check(not any(r.get(x) for x in ("objective","certificate","witness")) and r["proofLevel"]=="none",name)
        if worker: worker.close()
        ev=lines(d/"events.jsonl") if r["actualCalls"] else []
        check(sum(t["event"]=="START" for t in ev)==r["actualCalls"] and
              sum(t["event"]=="RETURN" for t in ev)==r["completedCalls"],"failure journal")
        records[name]={k:r[k] for k in ["actualCalls","completedCalls","status","diagnostic"]}
    class Deadline(Alloy):
        def execute(self,p,deadline):
            return super().execute(p,time.monotonic())
    class BadWorker(Alloy):
        def execute(self,p,deadline):
            return super().execute(p.with_name("nonexistent.als"),deadline)
    class BadDecode(Alloy):
        def execute(self,p,deadline):
            result=super().execute(p,deadline)
            result["assignment"]=[]
            return result
    class Limited(SMT):
        def __init__(self,incremental):
            super().__init__(incremental)
            self.solver=z3.Solver()
            self.solver.set(rlimit=1)
    class BadStack(SMT):
        def __init__(self,incremental):
            super().__init__(incremental)
            self.solver=z3.Solver()
            self.solver.push()
    try_run("expired","TIMEOUT",worker=Deadline(out/"expired.log"))
    try_run("missing-file","BACKEND_ERROR",worker=BadWorker(out/"missing.log"))
    try_run("injected-decode","INVALID_MODEL",worker=BadDecode(out/"decode.log"))
    with patch.object(search,"SMT",Limited):
        try_run("resource","UNKNOWN","smt")
    with patch.object(search,"SMT",BadStack):
        try_run("injected-stack","BACKEND_ERROR","smt")
    with patch.dict(os.environ,MACROATLAS_MATRIX_BYTES="1"):
        try_run("memory","CAPACITY")
    dump(out/"summary.json",records)
    return records
