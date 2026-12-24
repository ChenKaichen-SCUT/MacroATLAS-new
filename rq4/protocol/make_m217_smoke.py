#!/usr/bin/env python3
"""Generate a deterministic data-conversion check, never an RQ4 benchmark.
Source: <MacroATLAS-new>/spec/round5/rers/m217.aut at 27cdf60.
Does not solve anything or prove completeness of the model.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
from math import gcd
from collections import deque

DIGEST = "e729649d19b6e6118c81b5881804132b70abbad3e6f642016577fd12f5c3aba0"
AP = ("i/ai1_ce1", "i/usr1_ai2_re5", "i/usr1_ai2_re6", "i/usr1_ai4_re3")
A = """fact {
    root in G
    root.l in Imply
    root.l.l = x0
    root.l.r in F
}"""
B = """one sig G0 extends G {}
one sig Imply0 extends Imply {}
one sig F0 extends F {}
fact {
    root = G0
    G0.l = Imply0
    Imply0.l = x0
    F0 in root.*(l+r)
    maxsome[2] subDAG[root] & (G0->Imply0 + Imply0->x0 + Imply0->F0 + F0->x2)
}"""
def need(pred, msg):
    if not pred:
        raise ValueError(msg)

def decode(data):
    need(hashlib.sha256(data).hexdigest()==DIGEST, "expected the pinned, unmodified LF git blob")
    head,*lines = data.decode('utf-8').splitlines()
    need(head=='des (0,2226,14)' and len(lines)==32, "unexpected header or body")
    edges = []
    seen = {0}
    for row in lines:
        m = re.fullmatch(r'\((\d+),"([^"]+) / ([^"]+)",(\d+)\)',row)
        need(m is not None, "unsupported transition")
        u, i, o, v = m.groups()
        need(0 <= int(u) < 14 and 0 <= int(v) < 14,"state outside header")
        edges.append((int(u),'i/'+i,'o/'+o,int(v)))
    todo = deque([0])
    while todo:
        state = todo.popleft()
        for a,_,_,b in edges:
            if state == a and b not in seen:
                seen.add(b)
                todo.append(b)
    return edges,sorted(seen)

def walk(edges, route, j):
    q = [0]
    events = []
    for k in route:
        need(0<=k<len(edges),"bad edge index")
        src,i,o,dst = edges[k]
        need(q[-1]==src,"discontinuous walk")
        events.extend([i,o])
        q.append(dst)
    need(0<=j<len(route) and q[-1]==q[j],"loop must close at full state")
    word = [tuple(int(a==event) for a in AP) for event in events]
    return dict(edges=route,states=q,events=events,word=word,loop=2*j)
def item(w,j,k):
    return w[k if k<len(w) else j+(k-j)%(len(w)-j)]

def same_word(w,j,z,r):
    a,b = len(w)-j,len(z)-r
    return all(item(w,j,k)==item(z,r,k) for k in range(max(j,r)+a*b//gcd(a,b)))

def align(w,j,H):
    need(0<=j<len(w)<=H,"invalid lasso")
    z,r = [item(w,j,k) for k in range(H)], H-(len(w)-j)
    need(same_word(w,j,z,r),"periodic extension changed the word")
    return z,r

def response(w,j,k):
    # Semantics of the teaching property G(x0 -> F xk) only.
    # At i, every reachable future position occurs before the second visit.
    for i,x in enumerate(w):
        if x[0] and not any(y[k] for y in w[min(i,j):]):
            return False
    return True

def emit_text(w,j):
    return ";".join(",".join(map(str,v)) for v in w)+"::"+str(j)
def labels(w,j):
    return [response(w,j,i) for i in (1,2,3)]

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("aut", type=Path)
    a.add_argument("new_output", type=Path)
    p=a.parse_args()
    edges,reachable=decode(p.aut.read_bytes())
    cases=[("P1",[0,1,3],0,[True,False,True]),
           ("P2",[0,1,3,0,2],0,[True,True,True]),
           ("N1",[0,2],0,[False,True,False]),
           ("H1",[0,1,4,10],0,[True,False,False])]
    for path,j in [([0,1],0),([0,3],0),([0,2],2)]:
        try: walk(edges,path,j)
        except ValueError: pass
        else: raise RuntimeError("invalid path accepted")
    details={}
    for name,path,j,expect in cases:
        ex=walk(edges,path,j)
        ex["truth"]=labels(ex["word"],ex["loop"])
        need(ex["truth"]==expect,"unexpected truth values")
        details[name]=ex
    H=max(len(details[k]["word"]) for k in ("P1","P2","N1"))
    need(H==10,"unexpected common length")
    pos,neg=[],[]
    for k,r in [("P1",4),("P2",0),("N1",6)]:
        ex=details[k]
        w,j=align(ex["word"],ex["loop"],H)
        need(j==r and labels(w,j)==ex["truth"],"bad extension")
        ex["alignedLoop"]=j
        (pos if ex["truth"][0] else neg).append(emit_text(w,j))
    # Adversarial checks. Repeating the last frame is not period alignment.
    need(not same_word(details["N1"]["word"],0,details["N1"]["word"]+
                       [details["N1"]["word"][-1]]*6,6),"bad padding accepted")
    prefix="\n---\n".join(["\n".join(pos),"\n".join(neg)])
    common=prefix+"\n---\nG,F,!,U,&,|,->,X\n---\n[15]\n---\n---\n"
    s_input=prefix+"\n---\n---\na,b,c,d"
    keep=dict(usage="SMOKE_ONLY", source_sha256=DIGEST, declared_transitions=2226,
              listed_edges=len(edges), reachable_states=reachable,
              unlisted_or_unreachable_states=sorted(set(range(14))-set(reachable)),
              complete_model_claim=False, projected_AP=AP, samples=details,
              truth_columns=["reference G(x0 -> F x1)", "damaged G(x0 -> F x2)",
                             "overfit G(x0 -> F x3)"], common_train_length=H,
              caveat="Hand-chosen property and sample data, excluded from every formal count.")
    dest=p.new_output
    dest.mkdir(parents=True,exist_ok=False)
    for name,blob in {
        "input/A.trace":common+A+"\n",
        "input/B.trace":common+B+"\n",
        "input/S.trace":s_input,
        "input/S.sketch":"G(->(a,F(?1)))",
        "private/check.json":json.dumps(keep,ensure_ascii=False,indent=2)+"\n",
    }.items():
        path=dest/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(blob.encode("utf-8"))
    print("SMOKE_DATA_OK","listed=32","reachable="+str(len(reachable)),
          "loops=4,0,6","hidden_rejects_overfit=yes","solver_calls=0")
if __name__=="__main__":
    main()
