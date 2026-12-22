"""Encoding sizes only, fixed rectangle and circuit. No solver or replay."""
from pathlib import Path
import json,sys
from batch import options
from release import frontend,blocks,domain,encoding,search
from audit5.source import read,verify_graph


def run(micro):
    path=micro/"inputs/wide.json"
    p=frontend.load(path)[2]
    a=domain.allocate(p,p["B"])
    for width,one,two in [("1","on","on"),("3","off","off"),("3","on","off"),("3","off","on"),("3","on","on")]:
        o=options(blockWidth=width,firstQuotient=one,sampleQuotient=two)
        plan=blocks.analyze(p,a,o)
        book=blocks.catalog(p,plan)
        m=encoding.construct(p,a,o,plan,book,physical=4)
        m.request(dict(kind="FEASIBLE",b=0,m=3,locks=[]))
        print(json.dumps(dict(width=width,first=one,sample=two,raw=book["raw"],firstCount=book["globalCount"],
             finalCount=book["sampleCount"],gates=len(m.c.defs)-2,inputs=len(m.c.inputs),
             bytes=len(m.c.alloy().encode()),work=book["work"])))
    graph=json.loads((micro/"wide/result.json").read_bytes())["witness"]
    assert verify_graph(read(path),4,graph)["objective"]==[3]


if __name__=="__main__":run(Path(sys.argv[1]))
