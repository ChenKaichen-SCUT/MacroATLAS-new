"""Mutate a disposable evidence copy. Always restore and revalidate the control."""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import json,shutil,sys
from audit5 import active
from audit5.model import read,same
from audit5.source import Invalid
from audit5.certificate import verify,invocation


def put(f,v):
    f.write_text(json.dumps(v,sort_keys=True)+"\n")


def early():
    # No producer. SS=(one unary, no binary), extension must cross M or K.
    for k,m in [(0,2),(1,1),(1,2),(0,1)]:
        q=dict(after=[1,0],m=2,b=1,locks=[],threshold=None,incumbent=[0,-1])
        r=(k,(1,-2),None,{"nodes":[["x0",[]]]+[["F",[0]]]*m})
        assert active.accepts(r,q)==(m==2 or k==1)
        assert not active.accepts((k,(0,-1),None,r[3]),q)
    f=dict(C=4,target=3,need=1,mandatory=1,low=0,d=0,U=1,operators=True,distinct=[],
           ranks=[2,0],upper=[2,0],cost=True)
    for i,bad in enumerate([dict(X="BOUND"),dict(Y="EMPTY"),dict(competitive=[1,0])]):
        actual=active.exterior(f,2,0,[1,-1],True)
        assert actual["competitive"] is None and actual["X"]["reason"]==actual["Y"]["reason"]=="OPEN"
        try:same(actual|bad,actual,"residual rule "+str(i))
        except Invalid as e:print("reject",str(e))
        else:raise AssertionError
    for version in [active.VERSION,"release-r6.2"]:
        try:invocation(dict(protocol=version),{},None,None)
        except Invalid as ex:print("reject",version,ex)
        else:raise AssertionError


def attack(root,name,change,reason):
    spec=read(root/"config"/(name+".json"))
    source=Path(spec["request"])
    original=root/name
    def control(d):
        return verify(source,d,True,config=spec["options"],timeout_ms=spec["timeout"])
    ok=control(original)
    with TemporaryDirectory() as temp:
        run=Path(temp)/name
        shutil.copytree(original,run)
        file=run/"result.json"
        r=read(file)
        stage=r["scopes"][-1]
        summary=stage["rounds"][-1]
        sd=run/("scope-"+str(stage["request"]))
        rd=sd/"step-{}-{}-{}".format(*(summary[k] for k in ("step","m","b")))
        def edit(f,fun):
            d=read(f)
            fun(d)
            put(f,d)
        if change=="B":edit(sd/"bounds.json",lambda z:z["allocation"].update(effective=0))
        elif change=="alias":edit(sd/"bounds.json",lambda z:z["allocation"]["aliases"].update(B="B"))
        elif change=="counts":
            summary["candidate"]["values"].update(operatorAll=0,binaryReach=1)
        elif change=="upper":edit(sd/"target.json",lambda z:z["upper"].__setitem__(0,1))
        elif change=="vacant":edit(sd/"target.json",lambda z:z.update(distinct=[0],d=1))
        elif change=="difference":
            fileq=rd/"queries.jsonl"
            seq=[json.loads(s) for s in fileq.read_text().splitlines()]
            assert seq[0]["query"]["kind"]=="DELTA"
            seq[0]["query"]["after"][0]=0
            fileq.write_text("".join(json.dumps(i)+"\n" for i in seq))
        elif change=="prev":summary["prev"]=0
        elif change=="missing":stage["rounds"].pop(0)
        elif change=="shift":edit(rd/"goals.json",lambda z:z["levels"][-1].update(shift=999))
        elif change=="lock":summary["locked"]=[12]
        elif change=="coverage":del summary["outside"]["X"]
        elif change=="equal":summary["outside"]["X"]["edge"]+=1
        elif change=="text":r["expectation"].update(status="EXHAUSTED")
        elif change=="extent":r.update(domain="COMPLETE@final-scope")
        elif change=="cost":summary["elapsedNs"]=0
        elif change=="cache":edit(sd/"representative-proof.json",lambda z:z["work"].update(tables=0))
        elif change=="shape":edit(sd/"observation-plan.json",lambda z:z.update(shapes=[[1,1]]))
        elif change=="G":edit(sd/"representative-proof.json",lambda z:z.update(exterior=[]))
        elif change=="frame":r["actualCalls"]+=1
        elif change=="start":
            f=run/"events.jsonl"
            f.write_text("".join(f.read_text().splitlines(True)[1:]))
        elif change=="protocol":edit(run/"command.json",lambda z:z.update(protocol="release-r6.2"))
        elif change=="grade":r["proofLevel"]="source-enumerated"
        elif change=="bytes":(run/"input.trace").write_bytes(b"x")
        elif change=="status":r.update(status="TIMEOUT")
        elif change in ("model","nanosecond"):
            j=rd/"queries.jsonl"
            e=run/"events.jsonl"
            queries,events=([json.loads(x) for x in f.read_text().splitlines()] for f in (j,e))
            item=queries[0]
            start,end=events[2*item["call"]-2:2*item["call"]]
            if change=="model":
                path=run/item["model"]
                blob=path.read_bytes()
                pos=blob.index(b"\n  ",blob.index(b"fact {"))+2
                changed=blob[:pos]+b"!"+blob[pos+1:]
                assert len(blob)==len(changed) and blob!=changed
                path.write_bytes(changed)
                item["modelHash"]=start["modelHash"]=sha256(changed).hexdigest()
            else:
                item["solveNs"]=end["solveNs"]=end["atNs"]-start["atNs"]-end["translateNs"]+1
            for f,rows in ((j,queries),(e,events)):
                f.write_text("".join(json.dumps(x)+"\n" for x in rows))
        else:raise AssertionError(change)
        put(rd/"result.json",summary)
        put(file,r)
        try:control(run)
        except Invalid as ex:
            assert reason in str(ex),(change,reason,ex)
            print(name,change,"reject",ex,"positive",ok["calls"])
        else:raise AssertionError("false acceptance "+change)
    assert control(original)==ok


def attacks(root):
    for name,change,why in [
        ("raised","B","scope and inference"),("late","alias","scope and inference"),
        ("hidden","counts","inheritance and locks"),("json-count","upper","global proof"),
        ("vacant","vacant","global proof"),("late","difference","exact lock"),
        ("ties-grow","prev","rectangle predecessor"),("m-only","missing","rectangle predecessor"),
        ("mixed","shift","ranks and occurrences"),("late","lock","inheritance and locks"),
        ("late","coverage","exterior coverage"),("late-tie","text","match status"),
        ("ties","equal","exterior coverage"),("fixed","extent","claim extent"),
        ("first","extent","claim extent"),("late","shape","consumer plan"),
        ("wide","cache","table constructions"),("x-guard","G","classes"),
        ("late","model","complete decision correspondence"),("late","protocol","command fields"),
        ("late","start","start fields"),("late","frame","accounting"),("late","nanosecond","backend duration"),
        ("late","bytes","trace"),("late","grade","source proof label"),("late","status","failed result fields")]:
        attack(root,name,change,why)


if __name__=="__main__":
    early()
    if len(sys.argv)>1:attacks(Path(sys.argv[1]))
