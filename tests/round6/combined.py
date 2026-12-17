"""Interactions not exercised by the archived matrices. Run after decisions.py."""
import json
from pathlib import Path
import sys
import time
from tempfile import TemporaryDirectory
from release.search import solve,config,Alloy
from audit5.certificate import verify
from audit5.source import Invalid

if not __debug__: raise RuntimeError("enable assertions")
out=Path(sys.argv[1])
inputs=out/"inputs"
key="alias-delta"
f=inputs/"Binding.json"
t=f.with_suffix(".trace")
t.write_text("1---0---F,&---[2]------one sig A extends F {} one sig B extends A {} {this.l=x0} "
             "soft[1] fact {some (And & childrenAndSelfOf[root])}")
f.write_text(json.dumps(dict(schema=1,trace=t.name,B=3,objectives=[
    dict(kind="retain-pairs",items=[["A","x0"],["B","x0"]])]))+"\n")
o=config(search="guided",blockWidth="enhanced")
(inputs/(key+".options.json")).write_text(json.dumps(o)+"\n")
r=solve(f,out/key,o)
assert r["status"]=="OPTIMAL" and r["objective"]==[1,1,2],r
w=Alloy(out/"replay.txt")
def replay(path,status):
    assert w.execute(path,time.monotonic()+60)["status"]==status
try:
    a=verify(f,out/key,True,config=o,replay=replay,timeout_ms=120000)
finally:
    w.close()
assert a["deltas"]==["IMPROVE"] and a["models"]==a["replayed"]
print(key,r["objective"],a)
record=out/"checked.json"
data=json.loads(record.read_bytes())
data[key]=dict(status=r["status"],objective=r["objective"],audit=a)
record.write_text(json.dumps(data,sort_keys=True)+"\n")

# Test grouped self at two owner tokens and a legal but out-of-enumerator
# numbering. The attacking graph remains a feasible, isomorphic optimum.
with TemporaryDirectory() as tmp:
    tmp=Path(tmp)
    f=tmp/"Ordered.trace"
    f.write_text("1---0---F---[2]------one sig A,B extends F {} {some this.l} fact {root=B B.l=A}")
    o=config(engine="tiny",search="full")
    r=solve(f,tmp/"run",o)
    assert r["witness"]["names"]==dict(A=1,B=2)
    assert verify(f,tmp/"run",config=o)["proofLevel"]=="source-enumerated"
    q=tmp/"run/scope-3/round-0/queries.jsonl"
    row=json.loads(q.read_bytes())
    g=row["candidate"]["witness"]
    g.update(root=1,names=dict(A=2,B=1),nodes=[["x0",[]],["F",[2]],["F",[0]]])
    q.write_text(json.dumps(row)+"\n")
    try: verify(f,tmp/"run",config=o)
    except Invalid as err:
        assert str(err)=="unordered enumeration witness"
        print("rejected",err)
    else: raise AssertionError("wrong Tiny origin")
