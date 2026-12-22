"""Finite source truth and discriminating claims. Run without a learner."""
import json,sys
from pathlib import Path
from audit5 import source as src,active
from audit5.model import same


def cases(kit):
    table=json.loads((kit/"baseline/expected.json").read_bytes())
    for name,settings in table.items():
        request=kit/"cases"/(name+".json")
        p=src.read(request)
        for setting,db in settings.items():
            mode="atlas-paper-cost" if setting=="paper" else "atlas-release"
            implicit=setting!="findAny"
            pool,_=src.truth(p,p["B"],mode,implicit)
            yield name,request,p,mode,implicit,db,pool


def check(kit):
    cells=steps=neg=0
    for name,_,p,mode,implicit,db,pool in cases(kit):
        old={}
        for cell in db["cells"]:
            m,b=cell["m"],cell["b"]
            q=dict(m=m,b=b,locks=[],incumbent=None,threshold=None,after=None)
            best=max((r for r in pool if active.accepts(r,q)),key=lambda r:r[1],default=None)
            same(best and best[2],cell["objective"],"objective")
            old[m,b]=best and best[1]
            same(old[m,b],cell["gains"],"gains")
            cells+=1
        for item in db["transitions"]:
            m,b=item["new"]
            ref=old[tuple(item["old"])]
            q.update(m=m,b=b,after=item["old"],incumbent=ref)
            hit=any(active.accepts(r,q) for r in pool)
            assert hit==item["satisfiable"] and (ref is None)==(item["query"]=="extension")
            steps+=1
            if hit and implicit and mode=="atlas-release" and item["old"]==[1,0]:
                if (name,item["new"]) in [("m-only",[2,0]),("b-only",[2,1]),("late",[2,1])]:
                    try:same(False,hit,"false negative "+name)
                    except src.Invalid as exc:
                        print("rejected",exc)
                        neg+=1
                    else:raise AssertionError
    assert (cells,steps,neg)==(168,333,3)
    print("source",cells,steps,neg)


if __name__=="__main__":check(Path(sys.argv[1]))
