"""Additional distinguishing decisions, interruption and certificate attacks."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from unittest.mock import patch

from audit5.certificate import verify
from audit5.source import Invalid
from release.search import config,solve,Alloy,MissingDecision
from release.backends import SMT
from release import encoding

if not __debug__: raise RuntimeError("enable assertions")
kit=Path(sys.argv[1]).resolve()
out=Path(sys.argv[2]).resolve()
reuse=sys.argv[3:]==["--mutations"]
out.mkdir(exist_ok=reuse)
inputs=out/"inputs"
inputs.mkdir(exist_ok=reuse)
repo=Path(__file__).resolve().parents[2]
worker=Alloy(out/"worker.txt")
checker=Alloy(out/"replay.txt")
checks={}


def save(path,data):
    path.write_bytes((json.dumps(data,sort_keys=True,ensure_ascii=False)+"\n").encode())


def fixture(key,body,ops="F,G",q=1,annotation=""):
    f=inputs/(key+".trace")
    f.write_text("1::0\n---\n0::0\n---\n"+ops+f"\n---\n[{q}]\n---\n"+annotation+"\n---\n"+body+"\n")
    return f


def replay(path,claim):
    reader=checker if path.suffix==".als" else SMT(False)
    assert reader.execute(path,time.monotonic()+60)["status"]==claim


def check(key,request,status,value,**options):
    options=config(**options)
    path=out/key
    save(inputs/(key+".options.json"),options)
    r=solve(request,path,options,worker=worker)
    assert (r["status"],r["objective"])==(status,value),(key,r.get("diagnostic"),r.get("status"),r.get("objective"))
    a=verify(request,path,True,config=options,replay=replay,timeout_ms=120000)
    assert a["proofLevel"]=="source-enumerated" and a["models"]==a["replayed"]
    checks[key]=dict(status=status,objective=value,audit=a)
    print(key,status,value,a["calls"],a["deltas"],a["scopeSequence"],flush=True)
    return r,a


def decisions():
    anchor=fixture("Anchor","one sig A extends G {} fact {root=A}")
    for width in ("narrow","enhanced"):
        r,_=check("protected-"+width,anchor,"OPTIMAL",[1],search="guided",blockWidth=width)
        assert r["formula"]=="G(x0)" and r["regions"]["unary"][0]["private"] is False
    check("none",fixture("None","pred ok[e:DAGNode->DAGNode] {no e} fact {ok[none] no (some F => none else l)}"),
          "OPTIMAL",[1],search="full")
    for key,program,mode in [
        ("improve","fact {some Literal} soft[2] fact {some (And & childrenAndSelfOf[root])} soft[1] fact {no Literal}","IMPROVE"),
        ("inherit","fact { root=x0 } soft[1] fact {no Literal}","INHERIT")]:
        req=fixture(key,program,"&,F",3)
        _,a=check(key+"-delta",req,"OPTIMAL",[1,0,1] if key=="improve" else [0,1],
                  search="guided",blockWidth="enhanced",stride=2)
        assert mode in a["deltas"]
    r,a=check("scope",fixture("Scope","fact {#childrenAndSelfOf[root]=4}","F",3,"F(F(F(x0)))"),
              "OPTIMAL",[3],search="guided",scopePolicy="first-sat",expected=True)
    assert a["scopeSequence"]==[3,4] and r["expectation"]["status"]=="HIT"
    r,_=check("impossible",fixture("Siblings","one sig A extends F {} one sig B,C extends A {}"),
              "UNSAT",None,search="guided")
    assert r["actualCalls"]==0 and r["certificate"]=="STATIC_UNSAT"
    r,_=check("fixed",fixture("Fixed","fact {root in Until}","U,F"),"UNSAT",None,search="fixed",b=0)
    assert r["domain"].startswith("PREFIX")
    four=inputs/"Four.trace"
    four.write_text("1---0---F---[0]")
    r,_=check("any",four,"SAT",[],engine="tiny",expected=True,findAny=True)
    assert r["expectation"]["status"]=="EXHAUSTED"
    r,_=check("paper",kit/"cases/E0.json","OPTIMAL",[0],semantics="atlas-paper-cost",search="full")
    r,_=check("choice-smt",kit/"cases/ChoiceJson.json","OPTIMAL",[2,4],engine="smt",search="full",smtSession="incremental")
    assert r["witness"]["nodes"][r["witness"]["names"]["A"]][1]==[1]
    check("until-smt",kit/"cases/UntilMixed.trace","UNSAT",None,engine="smt",search="full")
    x=fixture("Later","fact {root in X}","X,G")
    r,_=check("x",x,"OPTIMAL",[1],search="guided",timeCircuit="profile",blockWidth="enhanced")
    assert r["formula"]=="X(x0)"
    save(out/"checked.json",checks)


def must_reject(action,reason):
    try: action()
    except Invalid as err:
        assert str(err)==reason,(err,reason)
        print("rejected",reason)
    else: raise AssertionError(reason)


def attacks(tmp):
    f=inputs/"Scope.trace"
    o=config(search="guided",scopePolicy="first-sat",expected=True)
    honest=out/"scope"
    assert verify(f,honest)["verificationScope"]=="internal-only"
    must_reject(lambda:verify(f,honest,config=dict(o,expected=False)),"requested options")
    must_reject(lambda:verify(f,honest,config=o,timeout_ms=1),"requested timeout")
    for name,reason in [
            ("version","unsupported evidence version, use the pinned historical verifier"),
            ("duplicate","duplicate key"),("serial","journal"),("extra","accounting"),
            ("stream","unterminated enumeration.jsonl"),("scope","unattributed or missing artifact"),
            ("orphan","unattributed file"),("dispatch","start fields"),("usage","decision layout"),
            ("region","region correspondence"),("proof","source proof label"),
            ("arbitrary","outcome fields"),("binding","consumer plan"),("evidence","scope and inference"),
            ("end","incomplete call"),("graph","graph schema"),("model","complete decision correspondence")]:
        path=tmp/name
        shutil.copytree(honest,path)
        file=path/"result.json"
        result=json.loads(file.read_bytes())
        journal=path/"events.jsonl"
        seq=[json.loads(x) for x in journal.read_bytes().splitlines()]
        def save_seq():
            journal.write_bytes(b"".join((json.dumps(v)+"\n").encode() for v in seq))
        if name=="version":
            z=path/"command.json"
            save(z,{k:v for k,v in json.loads(z.read_bytes()).items() if k!="protocol"})
        elif name=="duplicate": file.write_bytes(b'{"status":"UNSAT",'+file.read_bytes()[1:])
        elif name=="serial":
            seq[0]["call"]+=1
            save_seq()
        elif name=="extra":
            seq+=seq[-1:]
            save_seq()
        elif name=="end":
            seq.pop()
            save_seq()
        elif name=="dispatch":
            seq[0]["assignment"]=[]
            save_seq()
        elif name=="stream":
            z=path/"enumeration.jsonl"
            z.write_bytes(z.read_bytes()[:-1])
        elif name=="scope": shutil.copyfile(file,path/"scope-4/result.json")
        elif name=="orphan": (path/"decision-1.als").write_text("run {}")
        elif name=="proof": save(file,dict(result,proofLevel="source-enumerated"))
        elif name=="arbitrary": save(file,dict(result,answer=1))
        elif name=="model":
            z=path/seq[0]["model"]
            original=z.read_bytes()
            changed=original.replace(b"one sig",b"loneSIG",1)
            assert len(original)==len(changed) and changed!=original
            z.write_bytes(changed)
        elif name in ("binding","evidence"):
            z=path/"scope-4"/("observation-plan.json" if name=="binding" else "bounds.json")
            v=json.loads(z.read_bytes())
            if name=="binding": v["width"]=4
            else: v["allocation"]["bitwidth"]=8
            save(z,v)
        elif name in ("usage","graph","region"):
            model=next(v for v in seq if v["event"]=="START" and v["request"]==4)
            z=(path/model["model"]).parent/"queries.jsonl"
            records=[json.loads(x) for x in z.read_bytes().splitlines()]
            rec=records[0]
            if name=="usage":
                rec["layout"]["bytes"]+=1
                model["layout"]=rec["layout"]
                save_seq()
            elif name=="graph": rec["candidate"]["witness"]["falseName"]=1
            else: rec["candidate"]["regions"]["private"]+=1
            z.write_bytes(b"".join((json.dumps(v)+"\n").encode() for v in records))
        else: raise AssertionError(name)
        must_reject(lambda:verify(f,path,config=o),reason)
    path=tmp/"old-choice"
    shutil.copytree(out/"choice-smt",path)
    file=path/"result.json"
    save(file,dict(json.loads(file.read_bytes()),objective=[3,4]))
    must_reject(lambda:verify(kit/"cases/ChoiceJson.json",path),"attainer objective")
    bad=fixture("Invalid","fact {bad}")
    path=tmp/"source-reject"
    solve(bad,path,config())
    file=path/"result.json"
    save(file,dict(json.loads(file.read_bytes()),formula="x0"))
    must_reject(lambda:verify(bad,path),"source rejection fields")
    negative=tmp/"negative"
    shutil.copytree(out/"fixed",negative)
    file=negative/"result.json"
    save(file,dict(json.loads(file.read_bytes()),rank=0))
    must_reject(lambda:verify(inputs/"Fixed.trace",negative),"outcome fields")


def interrupts(tmp):
    class Broken:
        def __init__(self,status):
            self.status=status
        def execute(self,path,deadline):
            raise MissingDecision(self.status,"fault injected into a tiny constrained dispatch")
    f=inputs/"Anchor.trace"
    for why in ("UNKNOWN","BACKEND_ERROR","TIMEOUT"):
        path=tmp/why
        r=solve(f,path,config(),worker=Broken(why))
        assert r["actualCalls"]==1 and r["completedCalls"]==0 and r["status"]==why and not r["certificate"]
        must_reject(lambda:verify(f,path),"incomplete "+why)
        if why=="TIMEOUT":
            with (path/"events.jsonl").open("ab") as h: h.write(b'{"event":"FAILURE"}')
            must_reject(lambda:verify(f,path),"unterminated events.jsonl")
    for k in ("MACROATLAS_MATRIX_BYTES","MACROATLAS_GATE_LIMIT"):
        with patch.dict(os.environ,{k:"1"}):
            r=solve(f,tmp/k,config())
            assert r["status"]=="CAPACITY" and r["actualCalls"]==0
        must_reject(lambda:verify(f,tmp/k),"incomplete CAPACITY")
    def interrupt():
        raise MissingDecision("TIMEOUT","deliberate circuit checkpoint")
    try:
        encoding.Circuit(interrupt).variable("test")
    except MissingDecision as err: assert err.status=="TIMEOUT"
    else: raise AssertionError("no circuit deadline")


def entries(tmp):
    # Use a capture process outside the checkout. No extra backend calls.
    shutil.copyfile(kit/"cases/E0.json",tmp/"E0.json")
    shutil.copyfile(kit/"cases/E0.trace",tmp/"E0.trace")
    stub=tmp/"capture"
    stub.write_text("#!/usr/bin/env python3\nimport json,sys\nprint(json.dumps(sys.argv[1:]))\n")
    stub.chmod(0o755)
    cp=os.pathsep.join([str(repo/"target/classes"),str(repo/"lib/AlloyMax-1.0.3.jar"),
                        (repo/"target/runtime-classpath.txt").read_text().strip()])
    main=["java","-cp",cp,"cmu.s3d.ltl.extensions.ExtensionMain"]
    values=["--semantics=atlas-release","-f=E0.json","--mode=tiny","-T","10",
            "--timeout-ms=10000","--macro-debug=launch","--engine","tiny"]
    raw=subprocess.check_output(main+values,cwd=tmp,env=dict(os.environ,PYTHON=str(stub)))
    args=json.loads(raw)
    assert args==["-B",str(repo/"scripts/solve_extensions.py"),"--semantics=atlas-release",
                  "--request=E0.json","--engine=tiny","--timeout-ms=10000","--timeout-ms=10000",
                  "--output=launch","--engine","tiny"],args
    command=[sys.executable,"-B",str(repo/"scripts/solve_extensions.py")]
    for tag,extra,reason in [
        ("JVM",main+values+["--timeout=11"],"conflicting values for --timeout-ms"),
        ("SMT",[sys.executable,str(repo/"baselines/oracle/extensions.py")]+args[2:],"conflicting values for --engine"),
        ("short",command+args[2:]+["--sem=atlas-release"],"unrecognized arguments"),
        ("other",command+args[2:]+["--request=other.json"],"conflicting values for --request")]:
        failed=subprocess.run(extra,capture_output=True,cwd=tmp,text=True)
        assert failed.returncode==2 and reason in failed.stderr and not (tmp/"launch").exists(),failed
        print(tag,"rejected",reason)
    subprocess.run(main+values+["--semantics","atlas-release"],cwd=tmp,check=True)
    assert verify(tmp/"E0.json",tmp/"launch",config=config(engine="tiny"),timeout_ms=10000)["status"]=="UNSAT"
    print("JVM caller cwd, aliases, repeated equivalent forms and units OK")


try:
    if not reuse: decisions()
    with TemporaryDirectory() as d:
        tmp=Path(d)
        attacks(tmp)
        interrupts(tmp)
        entries(tmp)
finally:
    checker.close()
    worker.close()
