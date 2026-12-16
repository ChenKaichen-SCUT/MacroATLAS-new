"""Check even the redundant numeric ceilings in the reference table."""
from pathlib import Path
import json
import sys
import time

root,kit,prior,out=map(lambda p:Path(p).resolve(),sys.argv[1:])
sys.path.insert(0,str(root/"scripts"))
from audit5.joint import ENGINES, same, solve, config, Alloy, SMT, record, append, dump, sha, certificate, read

# The main suite already covers every distinct domain. A raised scope
# can leave a redundant b beyond its structural maximum in the table.
out.mkdir()
original=Alloy(out/"alloy.log")
independent=Alloy(out/"replay.log")
seen=set()
totals=dict(coverage=0,additional=0,actualCalls=0,models=0,replayed=0)


def replay(file,expected):
    tag=file.relative_to(out).as_posix()
    append(out/"replay.jsonl",dict(file=tag,event="start",sha=sha(file.read_bytes())))
    result=(SMT(False) if file.suffix==".smt2" else independent).execute(file,time.monotonic()+120)
    append(out/"replay.jsonl",dict(file=tag,event="end",expected=expected,**result))
    same(result["status"],expected,tag)


try:
    for name,item in read(kit/"expected-release.json").items():
        if item["status"]=="INVALID_INPUT": continue
        request=next(kit.glob("*/cases/"+name+".json"))
        for key,score in item["prefix_optima_by_reachable_b"].items():
            for engine in ENGINES:
                tag=f"{name}-{engine}-b{key}"
                if tag in seen: raise ValueError(tag)
                seen.add(tag)
                opts=config(engine,"fixed",b=int(key))
                if (prior/"run"/tag).exists():
                    result=read(prior/"run"/tag/"result.json")
                else:
                    folder=out/"run"/tag
                    result=solve(request,folder,opts,worker=original)
                    checked=certificate.verify(request,folder,True,config=opts,replay=replay)
                    row=record(result,checked,request,folder,out)
                    append(out/"verified.jsonl",dict(tag=tag,**row))
                    totals["additional"]+=1
                    totals["actualCalls"]+=result["actualCalls"]
                    for k in ("models","replayed"): totals[k]+=checked[k]
                same(result["options"],opts,tag)
                same(result["status"],"OPTIMAL" if score is not None else "UNSAT",tag)
                same(result["objective"],score,tag)
                totals["coverage"]+=1
finally:
    original.close()
    independent.close()
same(totals["models"],totals["replayed"],"model coverage")
dump(out/"summary.json",totals)
print(totals)
