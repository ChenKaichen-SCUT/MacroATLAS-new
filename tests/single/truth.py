"""Finite source criteria only. No encoder, learner, or production scheduler."""
from pathlib import Path
import json
import sys
from audit5 import source


def graph_sets(kit):
    folder=kit/"reference"
    for name,rows in json.loads((folder/"expected.json").read_bytes()).items():
        path=folder/"cases"/(name+".json")
        p=source.read(path)
        pool,hist=source.truth(p,p["B"])
        pts={(len(g["nodes"])-p["n"],k,tuple(v),tuple(o)) for k,v,o,g in pool}
        assert pts=={(m,k,tuple(v),tuple(o)) for m,k,v,o in rows["points"]}
        for k,v,o,g in pool:
            nodes=g["nodes"]
            edges={(i,j) for i,(_,xs) in enumerate(nodes) for j in xs}
            assert len(edges)==len(nodes)-p["n"]+sum(len(set(xs))==2 for _,xs in nodes)
        yield name,path,p,rows,pts,hist


def compare(kit):
    counts=[0,0,0,0]
    for name,_,p,r,pts,hist in graph_sets(kit):
        def best(m,b):
            return max(((g,o) for x,k,g,o in pts if x<=m and k<=b),default=(None,None))
        for key,i in (("prefixM",0),("cells",1)):
            for row in r[key]:
                m=row["m"]
                g,o=best(m,row.get("b",r["C"]))
                assert json.loads(json.dumps([g,o]))==[row["gains"],row["objective"]]
                counts[i]+=1
        for item in r["transitions"]:
            m,b=item["new"]
            i,j=item["old"]
            prior=best(i,j)[0]
            answer=any((x>i or k>j) and x<=m and k<=b and (prior is None or g>prior) for x,k,g,_ in pts)
            assert answer==item["satisfiable"]
            counts[2]+=1
        for m in range(1,r["C"]+1):
            for old in range(m):
                pre=best(old,r["C"])[0]
                new=best(m,r["C"])[0]
                assert any(old<x<=m and (pre is None or g>pre) for x,_,g,_ in pts)==(
                    new is not None and (pre is None or new>pre))
                counts[3]+=1
        print(name,len(pts),hist,r["prefixM"][-1]["objective"])
    assert counts[:3]==[45,65,120]
    print("one-dimensional, two-dimensional, rectangle transitions, prefix transitions",counts)


if __name__=="__main__":
    compare(Path(sys.argv[1]))
