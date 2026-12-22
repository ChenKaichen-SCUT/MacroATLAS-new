"""Check published records against separately generated options, without a learner."""
import sys,json,time,tempfile
from pathlib import Path
from batch import additional,scenarios,options,inspect_case
from challenges import inputs
from audit5.certificate import verify
from audit5.model import read


def review(kit,root,rev):
    start=time.monotonic_ns()
    count=0
    with tempfile.TemporaryDirectory() as directory:
        fixed=Path(directory)
        additional(fixed,kit)
        for tag,request,o,score in scenarios(fixed,kit):
            run=root/"micro"/tag
            r=read(run/"result.json")
            assert r["objective"]==score and r["engine"]=="macro" and not r["fallback"]
            inspect_case(tag,r)
            proof=verify(request,run,tag!="sentinel",config=o,timeout_ms=120000)
            assert proof==read(root/"micro/audit"/(tag+".json"))["check"]
            count+=1
            print("micro",tag,proof["proofLevel"],proof["calls"],flush=True)
        assert count==35
        for tag,q,ops,expr,meta,hand in inputs(rev):
            name=tag+".trace"
            (fixed/name).write_text(f"1::0\n---\n0::0\n---\n{ops}\n---\n[{q}]\n---\n\n---\n{expr}\n")
            req=fixed/(tag+".json")
            req.write_text(json.dumps(dict(schema=1,trace=name,B=q+1,**meta),indent=2,sort_keys=True)+"\n")
            o=options(stopRule="classic" if tag=="inherit" else "enhanced")
            run=root/"B"/tag
            proof=verify(req,run,True,config=o,timeout_ms=120000)
            assert read(run/"result.json")["objective"]==hand
            assert proof==read(root/"B"/(tag+".audit.json"))
            print("challenge",tag,proof["deltas"])
        for tag,tail in [("path","F---844------fact {root in F}"),
                ("large","F,G---4096------fact {root in F no G (all a,b,c,d:G | softno[2] F)}"),
                ("empty","prop---[4096]---x0---fact {root=x0}")]:
            req=fixed/(tag+".trace")
            req.write_text("1::0---0::0---"+tail)
            o=options(findAny=tag=="empty",expected=tag=="empty")
            proof=verify(req,root/"scalars"/tag,False,config=o,timeout_ms=120000)
            assert proof==read(root/"scalars"/(tag+".audit.json"))["report"]
            print("scalar",tag,proof["status"])
        proof=verify(kit/"cases/late.json",root/"C/forward",True,config=options(),timeout_ms=120000)
        assert proof["status"]=="OPTIMAL"
        print("forward",proof["status"])
    print("checkNs",time.monotonic_ns()-start)


if __name__=="__main__":review(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
