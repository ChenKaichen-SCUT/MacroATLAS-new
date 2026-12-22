"""Pinned ATLAS semantic diagnostic. Never called by production."""
from pathlib import Path
import subprocess,json,os,csv
from dispatch import REG,ROOT,safe,sha,launch
from independent import external,universe,raw,read,S as source

def require(ok,*why):
    if not ok: raise ValueError(*why)


def one(seq):
    x,=seq
    return x


def graph(p,text,actual):
    records=[line.split("\t") for line in text.splitlines()]
    def row(name): return one(x[1:] for x in records if x[0]==name)
    aliases=[f"x{i}" for i in range(p["n"])]
    s,q,names,excluded=row("REQUEST")
    require(int(s)==p["B"] and int(q)==p["B"]-p["n"] and names.split(",")==aliases,"scope")
    require((source.UNARY|source.BINARY)-set(excluded.split(","))==set(p["ops"]),"operators")
    traces=[(sign=="+",int(j),seq.split(";")) for label,sign,j,seq in
            (x for x in records if x[0]=="TRACE")]
    require(raw(traces)==raw(p["traces"]),"ordered trace semantics")
    elapsed,status=row("RETURN")
    out=dict(status=status,internalNs=int(elapsed),s=int(s),inputs=True)
    if status=="UNSAT": return out
    require(status=="SAT" and row("SCOPE")==[str(actual),"4"] and row("SATISFIABLE")==["true"],"actual command")
    signatures={x[1]:x[2].split(",") if x[2] else [] for x in records if x[0]=="SIG"}
    rel={x[1]:[y.split(",") for y in x[2].split(";")] if x[2] else [] for x in records if x[0]=="REL"}
    atom=lambda name: one(signatures[name])
    letters=[atom(x) for x in aliases]
    require(sorted(letters)==sorted(signatures["Literal"]),"literal signatures")
    ops=[(node,label) for label in p["ops"] for node in signatures[label]]
    all_ids=letters+[x for x,_ in ops]
    require(sorted(all_ids)==sorted(signatures["DAGNode"]) and len(all_ids)==len(set(all_ids)),"DAG universe")
    time=lambda i:atom("T"+str(i))
    limit=max(len(x) for _,_,x in traces)
    require(sorted(time(i) for i in range(limit))==sorted(signatures["SeqIdx"]),"time scope")
    require(sorted(rel["ordering/next"])==sorted([time(i-1),time(i)] for i in range(1,limit)),"time ordering")
    expected=[]
    for flag,prefix in [(True,"PT"),(False,"NT")]:
        for i,(_,j,x) in enumerate(v for v in traces if v[0]==flag):
            expected.append([atom(prefix+str(i)),time(len(x)-1),time(j)])
    require(sorted(expected)==sorted(rel["lasso"]),"loops")
    index=all_ids.index
    labels=aliases+[z for _,z in ops]
    nodes=[]
    for x,op in zip(all_ids,labels,strict=True):
        args=[]
        for k in "lr":
            children=[index(b) for a,b in rel[k] if a==x]
            require(len(children)==int(op in source.BINARY or k=="l" and op in source.UNARY),"role")
            args+=children
        nodes.append([op,args])
    g=dict(nodes=nodes,names={name:index(atom(name)) for name in p["names"]},root=index(one(one(rel["root"]))))
    z=source.verify_graph(p,actual,g)
    cost=len(set(map(tuple,rel["l"]+rel["r"])))
    require(all(a in all_ids and b in all_ids for a,b in rel["l"]+rel["r"]),"edge")
    require(z["Eall"]==cost,"full union score")
    out.update(verifiedGraph=z["structural"] and all(z["samples"]),witness=g,sourceValues=z,
               objective=z["objective"],directions=z["directions"],cost=cost,
               formula=one(row("FORMULA")),signatures=signatures,relations=rel)
    return out

def probe(out,commit):
    official=Path(os.environ["ATLAS"]).resolve()
    def git(*args):return subprocess.check_output(["git","-C",str(official),*args]).decode().strip()
    assert git("rev-parse","HEAD")==REG["atlas"].split()[0] and not git("status","--porcelain")
    jar=official/"lib/AlloyMax-1.0.3.jar"
    h=sha(jar.read_bytes())
    assert h==REG["sha256"]["lib/AlloyMax-1.0.3.jar"]
    driver=out/"driver"
    with (out/"logs/probe-build.txt").open("xb") as f:
        subprocess.run(["sh","tests/closure/probe.sh"],env=dict(os.environ,DRIVER=str(driver)),check=True,stdout=f,stderr=f)
    cp=str(driver)+":"+(driver/"atlas.cp").read_text().strip()
    (out/"external").mkdir()
    (out/"external/installation.json").write_bytes(raw(dict(commit=git("rev-parse","HEAD"),jar=h,
        backend="SAT4JMax",classes={str(x.relative_to(official)):sha(x.read_bytes()) for x in sorted(
           (official/"target/classes").rglob("*.class"))})))
    for tag in REG["budget"]["original"]:
        key=tag.split("-")[0]
        mode="default" if "-" in tag else "final"
        req=out/"requests"/(key+".trace")
        digest=sha(safe(req))
        assert digest==REG["kit"]["examples/"+req.name]
        row=dict(stage="final",candidate=commit,engine="ATLAS",task=tag,source="kit",sha256=digest,cold=0)
        cmd=["java","-Xmx3g","-cp",cp,"ProbeKt",str(req),mode,str(out/"external"/(tag+".als"))]
        code=launch(out,row,cmd)
        print("external",tag,code,flush=True)
    assert not git("status","--porcelain")

def inspect(out,dest):
    result={}
    statuses={x["task"]:x["code"] for x in rows_exit(out)}
    for tag in REG["budget"]["original"]:
        key=tag.split("-")[0]
        p=external(out/"requests"/(key+".trace"))
        text=(out/"logs"/("ATLAS-"+tag+".txt")).read_text()
        req=out/"requests"/(key+".trace")
        s=p["B"]
        lengths=[len(xs) for _,_,xs in p["traces"]]
        exposed=sorted({"X","Until"}&set(p["ops"]))
        risk=len(set(lengths))>1 and bool(exposed)
        rawscope=list(range(min(max((s-p["n"])//2,3),6),s,2))+[s] if "-" in tag else [s]
        actual=next((int(line.split("\t")[1]) for line in text.splitlines() if line.startswith("SCOPE\t")),s)
        assert actual in rawscope
        attempted=rawscope[:rawscope.index(actual)+1]
        model=out/"external"/(tag+".als")
        assert model.is_file() and "OPTIONS\tSAT4JMax\t1\tfalse\ttrue" in text
        code=model.read_text()
        assert "minsome l + r" in code and "for %d DAGNode" in code
        hard=req.read_text().split("---",5)[5].strip()
        assert "".join(hard.split()) in "".join(code.split())
        if risk:assert "i.(next+lasso)" in code
        scopes={k:universe(p,k)[0][-1] for k in set(attempted+[s])}
        value=scopes[actual]
        if statuses[tag]:
            assert "Exception" in text and statuses[tag]>0
            observed=dict(status="TOOL_ERROR",reason=text[-2000:])
        else:observed=graph(p,text,actual)
        state=observed["status"]
        optimum=(state=="UNSAT" and not value["feasible"]) or (state=="SAT" and observed["verifiedGraph"]
              and observed["objective"]==value["objective"] and observed["directions"]==value["directions"])
        multi=len(value["directions"] or [])>1 or "maxsome" in hard or "soft fact" in hard
        mismatch=state=="SAT" and observed["verifiedGraph"] and not optimum
        report=dict(input="MATCHED",scope="MATCHED" if s==actual else "MISMATCH",
                    successor="MISMATCH" if risk else "MATCHED",hard="MATCHED",
                    objectives=("MISMATCH" if mismatch else "UNVERIFIED" if multi else "MATCHED"),
                    guarantee="TOOL_ERROR" if state=="TOOL_ERROR" else "UNVERIFIED" if optimum else "MISMATCH")
        if state=="TOOL_ERROR":report.update(input="UNVERIFIED",hard="UNVERIFIED",objectives="TOOL_ERROR")
        reasons=["No adapter-level optimality certificate in the public return"]
        if multi:reasons.append("inspect rank/duplicate translation separately")
        if risk:reasons.append("short row may require extra global next in addition to the loop target")
        if s!=actual:reasons.append("first SAT at smaller scope")
        if not optimum:reasons.append("does not establish source optimum even at returned scope")
        if mismatch:reasons.append("feasible returned vector differs from exhaustive optimum")
        result[tag]=dict(axes=report,observation=observed,originalLengths=lengths,exposed=exposed,requested=s,
                         attempted=attempted,actual=actual,scopeEvidence=scopes,effective=source.scope(p,actual)[0],
                         labelCaps=source.scope(p,actual)[1],finiteOptimal=optimum,
                         eligible=all(x=="MATCHED" for x in report.values()),reason=". ".join(reasons))
    (dest/"comparison.json").write_bytes(raw(result))
    with (dest/"comparison.tsv").open("w") as f:
        w=csv.writer(f,delimiter="\t",lineterminator="\n")
        w.writerow(["id","attempted","status","cost","display","source final","input","scope","successor","hard-constraints",
                    "objectives","returned-guarantee","own-scope exact","eligible","reason"])
        for k,item in result.items():
            z=item["observation"]
            w.writerow([k,item["attempted"],z["status"],z.get("cost"),z.get("objective"),
                        item["scopeEvidence"][item["requested"]]["objective"],*item["axes"].values(),
                        item["finiteOptimal"],item["eligible"],item["reason"]])
    return result

def rows_exit(out):
    return [json.loads(x) for x in (out/"exits.jsonl").read_bytes().splitlines() if json.loads(x)["engine"]=="ATLAS"]
