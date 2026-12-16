"""External data are consumed here, never by a search backend."""
import argparse
import csv
import json
from pathlib import Path
from source import Invalid, read, read_bytes, check, truth, optimum, sha, scope, verify_graph


def pinned(kit, native):
    expected = json.loads((kit/"expected-release.json").read_bytes())
    with native.open() as f:
        executed = {r["name"]:r for r in csv.DictReader(f,delimiter="\t")}
    rows = {}
    for request in sorted(kit.glob("*/cases/*.json")):
        key = request.stem
        ref = expected[key]
        result = executed[key]
        check(sha(request.with_suffix(".trace").read_bytes()) == ref["trace_sha256"],key)
        try:
            p = read(request)
        except Invalid as err:
            check(ref["status"]=="INVALID_INPUT" and result["result"]=="ErrorSyntax",key)
            rows[key] = dict(status="INVALID_INPUT",reason=str(err))
            continue
        b = p["B"]
        eff = scope(p,b)[0]
        check(eff==ref["scope_for_this_fixture"]==int(result["effective"]) and
              int(result["request"])==b,"scope",key)
        pool,table = truth(p,b)
        prefixes = {k:optimum(pool,int(k)) for k in ref["prefix_optima_by_reachable_b"]}
        value = optimum(pool,eff)
        check(prefixes==ref["prefix_optima_by_reachable_b"] and value==ref["objective"],key)
        check(result["result"]==("SAT" if pool else "UNSAT"),key)
        counts = set()
        for _,_,v,g in pool:
            if v==value:
                a = verify_graph(p,b,g)
                counts.add(tuple(a[t] for t in ("Vall","Vreach","Eall","Ereach")))
        if pool:
            check(set(map(tuple,ref["witness_counts_Vall_Vreach_Eall_Ereach"]))==counts and
                  tuple(int(result[k]) for k in ("V","A","E","EA")) in counts,key)
        rows[key] = dict(status="OPTIMAL" if pool else "UNSAT",effective=eff,prefixes=prefixes,
                         value=value,histogram=table,counts=sorted(counts))
    check(set(rows)==set(executed)==set(expected) and len(rows)==29,"inventory")
    return rows


def tiny(text,ops="F,G,X,!,U,&",B=4, lines="1;1::0\n---\n0;0::0"):
    return read_bytes(json.dumps(dict(schema=1,B=B,trace="source")).encode(),
                      (lines+"\n---\n"+ops+"\n---\n["+str(B-1)+"]\n---\n\n---\n"+text).encode())


def separation():
    a = [["x0",[]],["F",[0]],["F",[1]]]
    b = [["x0",[]],["F",[0]],["G",[1]]]
    left = [["x0",[]],["F",[0]],["G",[1]],["F",[2]],["F",[3]]]
    right = [["x0",[]],["F",[0]],["F",[1]],["G",[2]],["F",[3]]]
    for stmt,yes,no in [
        ("fact {root.l in F root in F}",a,b),
        ("fact {root.l in F}",left,right),
        ("fact {some x:F | some y:x.~l | y in F}",a,b),
        ("fact {one g:G | (all g:F | g in F) and g = root}",b,a),
        ("fact {all g:G | g in Literal and root in G}",a,b),
        ("fact {no G => root in F else root in X}",a,b),
        ("fact {all g:G | minsome (g.l & X)}",a,b),
        ("fact {some disj u,v:F | u->v in l}",a,b),
        ("fact {#({i,j:DAGNode | i->j in l} :> F) = 1 and no (G <: l)}",a,b),
        ("fun f[x:DAGNode]:set DAGNode {x.^(l+r)} pred g[n:DAGNode] {n in F} fact {g[root] and x0 in f[root]}",a,b),
        ("fact {some G iff root in F}",[["x0",[]],["G",[0]],["F",[1]]],a)
    ]:
        p=tiny(stmt,B=5)
        for graph,expected in [(yes,True),(no,False)]:
            r=verify_graph(p,5,dict(nodes=graph,root=len(graph)-1,names={}))
            check(r["structural"]==expected and all(r["samples"]),stmt)
    bad=["all and:F | some F","some or:G | some G","some G and g in G","some F in G",
         "some (F.l + l)","some (l & G)","no ^G","some ~F","some F.F","some (l <: F)",
         "some {x:F | x.l}","one disj x,x:F | x in F","a[x0]","all g:F | g.l in Literal g in F"]
    for expr in bad:
        try:
            tiny("fact {"+expr+"}")
        except Invalid:
            continue
        raise AssertionError(expr)
    for line in ("1:: 0 ","1::0 [注释]","1::","1::1"):
        check(tiny("fact {root in F}",lines=line+"\n---\n")["traces"]==[[True,0,["1"]]],line)
    for line in ("1::2","1::-1","2::","1,,0"):
        try:
            tiny("fact {root in F}",lines=line+"\n---\n")
        except Invalid:
            continue
        raise AssertionError(line)
    check(not truth(tiny("fact {root in X}",ops="X",B=2,lines="1;1::0\n---\n1::0"),2)[0],"ghost")
    return True


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("kit",type=Path)
    cli.add_argument("native",type=Path)
    cli.add_argument("out",type=Path)
    args=cli.parse_args()
    check(separation(),"controls")
    results=pinned(args.kit,args.native)
    args.out.write_text(json.dumps(results,indent=2)+"\n")
    print(len(results),"source judgements",sum(sum(r.get("histogram",{}).values()) for r in results.values()),
          "graphs",sum(len(r.get("prefixes",{})) for r in results.values()),"prefixes")
