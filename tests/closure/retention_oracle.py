"""Source universe first. Neither learner, nor certificate classifier, nor clauses supply the truth set."""
from independent import external,universe,replay,read,rows,same,raw
from pathlib import Path
from itertools import product
import json,sys


def audit(req,run,project=True):
    p=external(req)
    stats,graphs=universe(p)
    f=read(run/"target.json")
    ret=f["retention"]
    steps=read(run/"result.json")["steps"]
    for step in steps:
        assert step["gains"]==stats[step["m"]]["gains"]
        if step["transfer"]:
            assert all(g[0]<ret["P"] for _,_,g,_,ok in graphs if ok)
    if ret["enabled"]:
        assert len(set(map(tuple,ret["pairs"])))==ret["P"]
        if not ret["truncated"]:
            combos={ (sum(x[0] for x in z),sum(x[1] for x in z))
                     for z in product(*(t["options"] for t in ret["table"])) }
            same(ret["frontier"],sorted((j,min(y for x,y in combos if x==j)) for j in {x for x,_ in combos}))
        for graph,z,g,m,ok in graphs:
            if not ok:continue
            labels=graph["names"]|{f"x{i}":i for i in range(p["n"])}
            reached={graph["root"]}
            links={(i,j) for i,(_,args) in enumerate(graph["nodes"]) for j in args}
            for _ in graph["nodes"]:reached |= {v for u,v in links if u in reached}
            hit={(u,v) for u,v in ret["pairs"] if labels[u] in reached and (labels[u],labels[v]) in links}
            assert set(map(tuple,ret["required"]))<=hit<=set(map(tuple,ret["possible"]))
            assert g==[len(hit),-len(links)] and ret["lower"]<=len(hit)<=ret["upper"]
            assert len(links)==m+sum(len(set(k))>1 for _,k in graph["nodes"])
            for t in range(len(hit)+1):
                extra=0 if ret["truncated"] else min(d for r,d in combos if r>=t)
                assert len(links)>=max(f["E"],m+max(f["D"],extra),t+max(0,m-ret["p"]))
    r=read(run/"result.json")
    same(r["gains"],stats[-1]["gains"])
    return dict(prefixes=stats,bounds=ret,cnf=replay(p,stats,graphs,run) if project else [],
                queries=[v["query"] for q in sorted(run.glob("step-*/queries.jsonl")) for v in rows(q)])


if __name__=="__main__":
    cases=read(Path(sys.argv[1]))
    records={name:audit(Path(a),Path(b),proj) for name,(a,b,proj) in cases.items()}
    assert not any(x.startswith("release") or x.startswith("audit5.") and x!="audit5.source" for x in sys.modules)
    Path(sys.argv[2]).write_bytes(raw(records))
