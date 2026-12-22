"""Read-only external recheck. No learner, Java launcher or timing subprocess."""
from pathlib import Path
import csv
import json
import re
import sys
import hashlib
import statistics

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
from audit5 import source, certificate, model


def require(ok,*why):
    if not ok: raise ValueError(*why)


def one(seq):
    x,=seq
    return x


def formula(p,text):
    """The CSV column is a prefix term. It contains no global identities."""
    tokens=re.findall(r"->|x\d+|[!UFGX&|(),]",text)
    require("".join(tokens)==text,"tokens")
    it=iter(tokens)
    nodes=[[f"x{i}",[]] for i in range(p["n"])]
    def expr():
        token=next(it)
        if token.startswith("x"):
            require(int(token[1:])<p["n"],"AP")
            return int(token[1:])
        op=source.OPS[token]
        require(op in p["ops"] and next(it)=="(","operator")
        xs=[expr()]
        if op in source.BINARY:
            require(next(it)==",","arity")
            xs.append(expr())
        require(next(it)==")","closing")
        nodes.append([op,xs])
        return len(nodes)-1
    root=expr()
    require(next(it,None) is None,"trailing formula")
    return source.samples(p,nodes,root)


def cli(p,text):
    records=[x for x in csv.reader(text.splitlines()) if x and x[0].endswith(".trace")]
    if not records: return dict(status="EMPTY")
    record=one(records)
    require(len(record)==9,"CSV")
    sign=sum(x for x,_,_ in p["traces"])
    require(list(map(int,record[1:6]))==[sign,len(p["traces"])-sign,p["B"]-p["n"],p["n"],
            max(len(x[2]) for x in p["traces"])],"metadata")
    t,f=record[-2:]
    if t=="TO": return dict(status="TIMEOUT",internal=t)
    if t.startswith("ERR:"): return dict(status="ERR",internal=t)
    if f in ("UNSAT","-",""): return dict(status=f if f=="UNSAT" else "EMPTY",internal=t)
    results=formula(p,f)
    return dict(status="SAT",internal=float(t),formula=f,samples=results,
                verification="formula-only" if all(results) else "failed")


def graph(p,text):
    records=[line.split("\t") for line in text.splitlines()]
    def row(name): return one(x[1:] for x in records if x[0]==name)
    aliases=[f"x{i}" for i in range(p["n"])]
    s,q,names,excluded=row("REQUEST")
    require(int(s)==p["B"] and int(q)==p["B"]-p["n"] and names.split(",")==aliases,"scope")
    require((source.UNARY|source.BINARY)-set(excluded.split(","))==set(p["ops"]),"operators")
    traces=[(sign=="+",int(j),seq.split(";")) for label,sign,j,seq in
            (x for x in records if x[0]=="TRACE")]
    model.same(traces,p["traces"],"ordered trace semantics")
    elapsed,status=row("RETURN")
    out=dict(status=status,internalNs=int(elapsed),s=int(s),inputs=True)
    if status=="UNSAT": return out
    require(status=="SAT" and row("SCOPE")==[s,"4"],"actual command")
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
    z=source.verify_graph(p,p["B"],g)
    cost=len(set(map(tuple,rel["l"]+rel["r"])))
    require(all(a in all_ids and b in all_ids for a,b in rel["l"]+rel["r"]),"edge")
    require(z["objective"]==[cost],"union debit")
    out.update(verifiedGraph=z["structural"] and all(z["samples"]),witness=g,sourceValues=z,
               objective=[cost],formula=one(row("FORMULA")),samples=formula(p,one(row("FORMULA"))))
    require(out["samples"]==z["samples"],"same printed tree")
    return out


def compatible(p,bd):
    # At mixed lengths X/U may require an extra, unrestricted next tuple.
    # A necessary type count exhausting C can rule out every exposed label.
    total,caps=source.scope(p,p["B"])
    lengths=sorted({len(xs) for _,_,xs in p["traces"]})
    exposed=set(p["ops"])&{"X","Until"}
    fixed=sum(bd["labels"].get(k,0) for k in set(p["ops"])-exposed)
    match=len(lengths)==1 or not exposed or fixed>=total-p["n"]
    return dict(s=p["B"],n=p["n"],C=total-p["n"],effective=total,caps=caps,lengths=lengths,
                fixedNonSuccessor=fixed,exposed=sorted(exposed),matched=match)


def review(directory):
    freeze=model.read(directory/"freeze.json")
    plan=model.read(ROOT/"spec/single/study/plan.json")
    require(freeze["plan"]==plan and freeze["cleanBefore"] and
            model.read(directory/"finish.json")==dict(cleanAfter=True,cells=24),"plan and cleanliness")
    require(freeze["atlas"]=="e0cd7f88b309126421103d858617a0042138e39c","original")
    # Only documentation may change after measuring. Preserve the exact measured
    # documents under the candidate commit, and explicitly whitelist their paths.
    for path,h in freeze["candidate"]["sha256"].items():
        if path not in {"method/README.md","spec/single/mapping.md","spec/single/mapping.tsv","spec/single/evidence.md"}:
            require(hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==h,"candidate drift",path)
    require(len(list(directory.rglob("dispatch.json")))==24,"registration")
    last=0
    report={}
    for item in plan:
        key=item["id"]
        req=ROOT/"datasets/original"/item["path"]
        raw=req.read_bytes()
        require(source.sha(raw)==item["sha256"],"raw bytes")
        p=source.read_bytes(certificate.direct_bytes(req,raw),raw)
        row=report[key]={}
        d=directory/key
        for col in item["order"]:
            dest=d/col
            dispatch=model.read(dest/"dispatch.json")
            measurement=model.read(dest/"measurement.json")
            require(dispatch["column"]==col and dispatch["id"]==key and dispatch["source"]==item["sha256"]
                    and dispatch["candidate"]==freeze["candidate"]["commit"],"registration")
            a,b=measurement["startMonoNs"],measurement["endMonoNs"]
            require(last<=a<=b and b-a==measurement["wallNs"] and measurement["deadlineNs"]==30_000_000_000
                    and measurement["externalTimeout"]==(b-a>=30_000_000_000),"timing")
            last=b+measurement["cleanupNs"]
            rec=row[col]=dict(wall=(b-a)/1e9,exit=measurement["exit"])
            if measurement["externalTimeout"]:
                rec.update(status="TIMEOUT")
                continue
            if measurement["exit"]:
                if col=="M" and (dest/"run/result.json").is_file():
                    fail=model.read(dest/"run/result.json")
                    require(fail["witness"] is None and fail["certificate"] is None,"failed formal claim")
                    rec.update(status=fail["status"],diagnostic=fail["diagnostic"])
                else: rec.update(status="OOM" if measurement["reportedOOM"] else "ERROR")
                continue
            if col=="M":
                rec.update(certificate.verify(req,dest/"run",timeout_ms=30000))
            else:
                text=(dest/"stdout.txt").read_text()
                rec.update((graph if col=="S" else cli)(p,text))
        run=d/"M/run"
        bd=model.read(run/"bounds.json")["bounds"]
        row["domain"]=compatible(p,bd)
        if (run/"result.json").exists():
            r=model.read(run/"result.json")
            row["mechanism"]={k:r[k] for k in [*certificate.COUNTS,*certificate.CLOCKS,
              "inferenceNs","cleanupNs","proofNs","steps","firstVerifiedNs","certificate",
              "alloyRenderCalls","alloyParseCalls","kodkodTranslateCalls"]}
        else:
            row["mechanism"]=None
        m,s=row["M"],row["S"]
        equal=(m["status"]=="OPTIMAL" and s["status"]=="SAT" and s["verifiedGraph"]
               and m["objective"]==s["objective"])
        if row["domain"]["matched"] and m["status"] in ("OPTIMAL","UNSAT") and s["status"] in ("SAT","UNSAT"):
            require(equal or m["status"]==s["status"]=="UNSAT","matched-domain discrepancy",key)
        row["ratio"]=s["wall"]/m["wall"] if equal and row["domain"]["matched"] else None
        row["lower"]={k:bd[k] for k in "MDLEUB"}
        if key=="C1":
            step=one(r["steps"])
            require(m["objective"]==[4] and m["gains"]==[-4] and step["m"]==3 and step["w"]==18 and
                    step["M_lb"]==3 and step["E_lb"]==4 and step["D_lb"]>=1 and
                    m["proofLevel"]=="no-negative-decision" and step["byKind"]["LEVEL"]==[0]*5 and
                    all(r[k]==1 for k in ("actualCalls","completedCalls","verifiedCalls","baseBuilds",
                                          "baseLoads","solverInstances")),"PL2")
            args=[args for _,args in r["witness"]["nodes"] if args]
            require(len(args)==3 and sum(len(set(xs))==2 for xs in args)==1,"PL2 graph")
    return report


if __name__=="__main__":
    report=review(Path(sys.argv[1]))
    print(json.dumps(report,indent=2,sort_keys=True))
