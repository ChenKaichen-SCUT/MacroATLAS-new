"""Finite runs with genuine cyclic continuations, one input/output event per tick."""
import json
import re
from .model import ROOT, same
from .source import read, check, sha, samples


def parse(path):
    first,*rest=path.read_text().splitlines()
    q,h,n=map(int,re.fullmatch(r"des \((\d+),(\d+),(\d+)\)",first).groups())
    edges=[]
    for row in rest:
        m=re.fullmatch(r'\((\d+),"([^"]+) / ([^"]+)",(\d+)\)',row)
        a,x,y,b=m.groups()
        check(max(int(a),int(b))<n,"state")
        edges.append((int(a),x,y,int(b)))
    return q,h,edges


def path_of(q,edges,indexes,j):
    states=[q]
    labels=[]
    for k in indexes:
        a,x,y,b=edges[k]
        check(states[-1]==a,"not a transition")
        states.append(b)
        labels.extend(["input/"+x,"output/"+y])
    check(0<=j<len(indexes) and states[-1]==states[j],"missing loop edge")
    return dict(indices=indexes,states=states,events=labels,loop=2*j)


def event_tests(dst):
    out=[]
    for code,walks in [("two",[[0,1],[0,2]]),("m217",[[0,1,3],[0,2]])]:
        f=ROOT/"spec/round5/rers"/(code+".aut")
        q,h,edges=parse(f)
        paths=[path_of(q,edges,w,0) for w in walks]
        alphabet=sorted({"input/"+x for _,x,_,_ in edges}|{"output/"+y for _,_,y,_ in edges})
        event=next(x for x in paths[0]["events"] if x not in paths[1]["events"])
        for p,positive in zip(paths,[True,False]):
            p["oneHot"]=[alphabet.index(x) for x in p["events"]]
            p["positive"]=event in p["events"]
            same(p["positive"],positive,"F event")
        rows=[";".join(str(int(v==event)) for v in p["events"])+"::"+str(p["loop"]) for p in paths]
        text="\n---\n".join(rows+["F","[1]","F(x0)","fact {root in F root.l = x0}"])+"\n"
        name=dst/("events-"+code+".json")
        name.with_suffix(".trace").write_text(text)
        name.write_text(json.dumps(dict(schema=1,trace=name.with_suffix(".trace").name,B=2)))
        prob=read(name)
        check(all(samples(prob,[["x0",[]],["F",[0]]],1)),"classification")
        meta=dict(model=code,sourceHash=sha(f.read_bytes()),synthetic=code=="two",declared=h,
                  explicit=len(edges),alphabet=alphabet,AP=dict(x0=event),property="F x0",objective="minsome (l+r)",runs=paths)
        name.with_suffix(".events").write_text(json.dumps(meta,indent=2)+"\n")
        out.append(name)
    return out
