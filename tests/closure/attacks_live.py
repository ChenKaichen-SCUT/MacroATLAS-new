"""One positive origin per attack. Recompute secondary copies and ordinary seals."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json,shutil,sys
from independent import raw,rows,read,sha
from audit5 import source,certificate

def demand_hit(before,after):
    if before==after:raise AssertionError("mutation missed")

def attack(out,dest):
    record=[]
    def run(name,tag,change,reason="",accept=False):
        req=out/"requests"/(name+".trace")
        original=out/"runs"/name
        with TemporaryDirectory() as tmp:
            d=Path(tmp)/"run"
            shutil.copytree(original,d)
            def files():
                return {f.relative_to(d).as_posix():sha(f.read_bytes()) for f in d.rglob("*")
                        if f.is_file() and f.suffix not in (".log",)}
            before=files()
            r=read(d/"result.json")
            ev=rows(d/"events.jsonl")
            def put(path,x):path.write_bytes(raw(x)+b"\n")
            def putrows(path,x):path.write_bytes(b"".join(raw(z)+b"\n" for z in x))
            qs=[rows(d/f'step-{s["step"]}-{s["m"]}'/"queries.jsonl") for s in r["steps"]]
            bd=read(d/"bounds.json")
            change(r,ev,qs,bd,d)
            put(d/"bounds.json",bd)
            for step,queries in zip(r["steps"],qs):
                sd=d/f'step-{step["step"]}-{step["m"]}'
                put(sd/"result.json",step)
                putrows(sd/"queries.jsonl",queries)
            putrows(d/"events.jsonl",ev)
            put(d/"result.json",r)
            end=read(d/"end.json")
            end.update(resultHash=sha((d/"result.json").read_bytes()),eventsHash=sha((d/"events.jsonl").read_bytes()),elapsedNs=r["elapsedNs"])
            put(d/"end.json",end)
            after=files()
            demand_hit(before,after)
            try:certificate.verify(req,d,timeout_ms=30000,exhaustive=True)
            except source.Invalid as exc:
                assert not accept and reason in str(exc) and str(exc)!="seal",(tag,reason,exc)
                failure=str(exc)
            else:
                assert accept,tag
                failure="valid adjacent endpoints"
            record.append(dict(origin=name,attack=tag,expected=reason or "accept",observed=failure,
                         changes={f:h for f,h in after.items() if before.get(f)!=h}))

    def boundary(tag,over):
        def change(r,ev,qs,bd,d):
            t=r["timeline"]
            def index(name,step=1,q=None):
                return next(i for i,x in enumerate(t) if x["phase"]==name and x["step"]==step and x["logicalQuery"]==q)
            if tag=="cleanup":
                last=ev[-1]["atNs"]
                r["cleanupNs"]=r["elapsedNs"]-last+over
                t[-1].update(beginNs=last,endNs=r["elapsedNs"]+over)
                assert sum(r[k] for k in (*certificate.CLOCKS,"readNs","cleanupNs","inferenceNs"))<=r["elapsedNs"]
                return
            if tag=="append":
                i=next(i for i,x in enumerate(t) if x["phase"]=="APPEND")
                a=t[i]
                start=t[i-1]["endNs"]-over
                a["beginNs"]=ev[2*(a["messageSeq"]-1)]["startedNs"]=start
                # Keep all aggregate costs consistent even when the parent is moved.
                r["transportNs"]=sum(x["endNs"]-x["beginNs"] for x in t if x["messageSeq"])-sum(r[k] for k in ("solveNs","loadNs","appendNs"))
                r["steps"][0]["stats"]["transportNs"]=r["transportNs"]
                return
            if tag=="cross":
                i=index("build",2)
                delta=t[i-1]["endNs"]-over-t[i]["beginNs"]
            else:
                i={"build":index("build"),"base":index("base"),"inherit":index("inherit",2)}[tag]
                delta=t[i+1]["beginNs"]+over-t[i]["endNs"]
            for k in ("beginNs","endNs"):t[i][k]+=delta
        return change

    for name in ("D07","locks","D01","A06"):
        certificate.verify(out/"requests"/(name+".trace"),out/"runs"/name,timeout_ms=30000,exhaustive=True)
    for tag,reason in dict(build="phase window base",base="sequence clock",cleanup="phase window cleanup",
                           inherit="sequence clock",cross="phase window build",append="sequence clock").items():
        for over in (0,1):
            run("locks" if tag=="append" else "D07",tag+(" +1ns" if over else " touching"),
                boundary(tag,over),reason if over else "",not over)
    def inverted(r,ev,qs,*_):
        z=next(x for x in r["timeline"] if x["phase"]=="APPEND" and x["logicalQuery"]>1)
        z["beginNs"]=next(x["startedNs"] for x in ev if x.get("header",[""])[0]=="ASK")
        ev[2*(z["messageSeq"]-1)]["startedNs"]=z["beginNs"]
    def premature(r,ev,qs,*_):
        x=next(x for x in r["timeline"] if x["phase"]=="verify")
        r["firstVerifiedNs"]=qs[0][0]["checkedNs"]=x["endNs"]-1
    def wire(r,ev,qs,bd,d):
        path=d/ev[0]["payload"]
        path.write_bytes(path.read_bytes()+b"1 -1 0\n")
        h=ev[0]["header"]
        h[11]+=1
        h[12]=sha(path.read_bytes())
        ev[1]["reply"]=sha((" ".join(map(str,h))+" "+str(path.stat().st_size)).encode())
    def polarity(r,ev,qs,bd,d):
        path=d/ev[0]["payload"]
        data=path.read_bytes()
        path.write_bytes(data.replace(b"\n1 0\n",b"\n-1 0\n",1))
    def proof(r,e,q,bd,d):
        bd["bounds"]["facts"][0]["conclusion"].append([0,"","false"])
    def shift(r,*_):
        a=next(x for x in r["timeline"] if x["phase"]=="build" and x["step"]==2)
        b=next(x for x in r["timeline"] if x["phase"]=="build" and x["step"]==1)
        offset=b["beginNs"]-a["beginNs"]
        a.update(beginNs=b["beginNs"],endNs=a["endNs"]+offset)
    for name,tag,why,fn in [
        ("D07","middle borrowed gap","phase window build",shift),
        ("locks","append before previous ASK","sequence clock",inverted),
        ("locks","early attainer","verification order",premature),
        ("locks","missing","phase identity",lambda r,*_:r["timeline"].pop(1)),
        ("locks","negative","phase window",lambda r,*_:r["timeline"][1].update(beginNs=-1)),
        ("locks","bool","phase window",lambda r,*_:r["timeline"][1].update(endNs=True)),
        ("locks","orphan","surplus phases",lambda r,*_:r["timeline"].append(r["timeline"][-1])),
        ("locks","extra attr","phase identity",lambda r,*_:r["timeline"][0].update(duration=0)),
        ("locks","budget","budget sampling",lambda r,e,*_:e[0].update(budgetMs=1)),
        ("locks","wrong session","request frame",lambda r,e,*_:e[0]["header"].__setitem__(2,"a"*64)),
        ("locks","cursor","request frame",lambda r,e,*_:next(x for x in e if x.get("header",[""])[0]=="ASK")["header"].__setitem__(10,1)),
        ("locks","negative cost","worker cost",lambda r,e,*_:e[1].update(workNs=-1)),
        ("locks","duplicate reply","surplus frames",lambda r,e,*_:e.append(e[-1])),
        ("locks","extra clause","all clauses",wire),("A06","flipped unit","all clauses",polarity),
        ("locks","cross invocation","external bytes",lambda r,e,q,b,d:(d/"input.trace").write_bytes(b"different")),
        ("locks","downgrade","protocol",lambda r,*_:r.update(protocol="prefix-cnf-2")),
        ("locks","repeated bit","coverage",lambda r,e,*_:next(x for x in e if x.get("status")=="SAT")["assignment"].append(2)),
        ("locks","threshold","query record",lambda r,e,q,*_:next(x for x in q[0] if x["query"]["kind"]=="LEVEL")["query"].update(threshold=99)),
        ("D07","inherited source","step proof",lambda r,*_:r["steps"][1].update(fromCall=999)),
        ("D01","fake k","step proof",lambda r,*_:r["steps"][0].update(kAfter=2)),
        ("D01","wrong proof parent","step proof",lambda r,*_:r["steps"][0]["emptyProof"].update(parent="fake")),
        ("D01","double charge","query record",lambda r,e,q,*_:q[1][0]["region"].update(edge=3)),
        ("D01","unjustified conflict","conflict",lambda r,e,*_:e[1].update(index=1)),
        ("A06","insert fact","proof node 0",proof),
        ("A06","false guard","proof node",lambda r,e,q,b,*_:b["bounds"]["facts"][1].update(guard=[[0,1]])),
        ("A06","wrong span","R01 local",lambda r,e,q,b,*_:b["bounds"]["rewrites"][0].__setitem__(4,[]))]:
        run(name,tag,fn,why)
    dest.write_bytes(raw(record))
    print("controls and attacks",len(record))
if __name__=="__main__":attack(*map(Path,sys.argv[1:]))
