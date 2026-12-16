"""Use the independent fixed graph truth tables and check sources of guided claims."""
from collections import defaultdict
from copy import deepcopy
from pathlib import Path
import re,sys,json
from round3_random import normalized
from round3_graphs import save


def get(p):
    return json.loads(p.read_bytes())


def sources(request,analysis):
    # Independent scanner for the flat external test grammar. Skip comments without
    # moving the coordinate system. A block boundary terminates a preceding all.
    raw=request.with_suffix(".trace").read_text().split("---",5)[5].strip()
    src=re.sub(r"/\*.*?\*/|//[^\n]*",lambda m:" "*len(m[0]),raw,flags=re.S)
    starts=list(re.finditer(r"all\s+(\w+)\s*:\s*([^|]+?)\s*\|",src))
    def walk(tree):
        for t in tree:
            if t["kind"]=="forall":yield t
            yield from walk(t["parts"])
    scopes=[]
    for i,(m,t) in enumerate(zip(starts,walk(analysis["syntax"]),strict=True)):
        domain=m[2].replace("DAGNode - Literal","NonLiteral")
        assert (t["domain"],t["binder"],t["binderId"],t["start"])==(domain,m[1],i,m.start()),"raw domain"
        end=m.end()
        depth=0
        while end<len(src):
            if src[end] in ")}" and depth==0:break
            if depth==0 and src.startswith("all ",end):break
            depth+=int(src[end]=="(")-int(src[end]==")")
            end+=1
        scopes.append((m.end(),end,domain,i))
    terms=list(re.finditer(r"root\s+in\s+(\w+)|#\((\w+)\s*&\s*childrenAndSelfOf\[root\]\)\s*([=<>]+)\s*(\d+)",src))
    closed=sorted((c["clause"] for c in analysis["clauses"] if c["clause"]["rule"] in ("ROOT_LABEL","COUNT")),
                  key=lambda c:c["offset"])
    for m,c in zip(terms,closed,strict=True):
        assert (c["offset"],c["end"],c["a"])==(m.start(),m.end(),m[1] or m[2]),"raw term"
        if m[2]:
            assert (c["comparison"],c["limit"])==(m[3],min(get(request)["B"]+1,int(m[4]))),"threshold"
        dom,bid=next(((d,i) for a,b,d,i in scopes if a<=m.start()<b and
                      ("and" in src[a:m.start()] or "&&" in src[a:m.start()] or
                       not src[a:m.start()].strip(" (\t\n"))),(None,None))
        assert (c["domain"],c["binderId"])==(dom,bid),("lifted term",dom,bid,c)
        trigger=("ALWAYS" if dom in (None,"Literal","DAGNode") else "NON_LITERAL" if dom=="NonLiteral" else "LABEL")
        assert (c["trigger"],c["activationLabel"])==(trigger,dom if trigger=="LABEL" else None),"activation"


def verify(directory,request,table,analysis,proof):
    sources(request,analysis)
    r=get(directory/"result.json")
    signs=["MAX" if g["kind"].startswith("max") else "MIN" for g in get(request).get("objectives",[{"kind":"min-size"}])]
    assert proof["directions"]==signs,"objective direction"
    plan=proof["binaryPlan"]
    for k,v in table.values():
        assert not plan["infeasible"] and plan["kMin"]<=k<=plan["kMax"],"interval excludes feasible graph"
    assert plan==r["binaryPlan"]==analysis["binaryPlan"],"inconsistent plan"
    def inspect(d,b):
        best=min((v for k,v in table.values() if k<=b),default=None,
                 key=lambda v:tuple(-x if s=="MAX" else x for s,x in zip(signs,v,strict=True)))
        assert d["objective"]==best and d["status"]==("UNSAT" if best is None else "OPTIMAL"),(directory,b,best)
        if best is not None:
            g=normalized([[v["op"],*v["args"]] for v in d["dag"]])
            assert not d["bindings"] and table[g][0]<=b and table[g][1]==best,"witness"
    inspect(r,r["B"])
    for row in r["rounds"]:
        inspect(get(directory/row["evidence"]),row["b"])
    return dict(feasible=len(table),rounds=len(r["rounds"]),objective=r["objective"],certificate=r["certificate"])


def main(out,kit,baseline):
    sys.path.insert(0,str(kit))
    from compare_graphs import rows
    tables=defaultdict(dict)
    records={}
    errors={}
    for name,case,g,structure,sample,score in rows():
        table=tables[case]
        if structure and sample:
            table[normalized(g)]=(sum(len(node)==3 for node in g),score)
    for case,table in sorted(tables.items()):
        group="TZ" if case.startswith("T") else case[0]
        req=kit/"cases"/(case+".json")
        for sq in (["on"] if group=="P" else ["on","off"]):
            folder=out/"new"/group/(case+"-macro-guided-"+sq)
            a=get(folder/"analysis.json")
            z=get(folder/"bound-proof.json")
            records[folder.name]=verify(folder,req,table,a,z)
            if sq=="on" and case=="T26":
                for fault in ("domain","lift","trigger","direction","interval"):
                    bad,proof=deepcopy(a),deepcopy(z)
                    c=bad["clauses"][0]["clause"]
                    if fault=="domain":bad["syntax"][0]["parts"][0]["domain"]="Neg"
                    if fault=="lift":c.update(domain=None,binderId=None,trigger="ALWAYS",activationLabel=None)
                    if fault=="trigger":c.update(activationLabel="F")
                    if fault=="direction":proof["directions"][0]="MIN"
                    if fault=="interval":proof["binaryPlan"]["kMax"]=0
                    try:verify(folder,req,table,bad,proof)
                    except AssertionError as e:
                        errors[fault]=dict(reason=str(e),analysis=bad,proof=proof)
                    else:raise AssertionError(fault)
        if case in {"P1","P6","T19","T20"}:
            old=baseline/("before-"+case)
            r=get(old/"result.json")
            k,score=table[normalized([["x0"]])]
            assert k==0 and score==[1] and (r["status"]=="UNSAT" or r["objective"]>score)
            q=[json.loads(line) for f in old.glob("round-*/queries.jsonl") for line in f.read_text().splitlines()]
            if r["status"]=="OPTIMAL":
                assert any(x["status"]=="UNSAT" and x["probe"]["value"]==1 for x in q)
            errors[case]=dict(rejected=r["certificate"],old=r["objective"],counterexample=[["x0"]],
                objective=score,oldQueries=q,source=req.with_suffix(".trace").read_text().split("---")[-1])
    assert len(records)==88 and len(errors)==9
    save(out/"source-checks.json",records)
    save(out/"rejected.json",errors)
    print(json.dumps(dict(checked=len(records),counterexamples=list(errors))))


if __name__=="__main__":
    main(*map(lambda s:Path(s).resolve(),sys.argv[1:]))
