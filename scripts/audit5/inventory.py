"""Read-only checks of the original inputs. No decision, search or candidate generation."""
from collections import Counter
import csv
import json
from pathlib import Path
import re
from .source import check, verify_graph, read_bytes, scope, sha
from .model import ROOT, same
from release import domain,frontend
from verify_source_certificate import Source


def witness(text,p):
    toks=iter(re.findall(r"x\d+|->|[!&|FG(),]",text))
    nodes=[[f"x{i}",[]] for i in range(p["n"])]
    def parse():
        token=next(toks)
        if token.startswith("x"): return int(token[1:])
        check(next(toks)=="(","term")
        kids=[parse()]
        if token in ("->","&","|"):
            check(next(toks)==",","second port")
            kids.append(parse())
        check(next(toks)==")","end")
        nodes.append([{"->":"Imply","&":"And","|":"Or","!":"Neg"}.get(token,token),kids])
        return len(nodes)-1
    top=parse()
    check(next(toks,None) is None,"trailing witness")
    eta={}
    for name,(_,op) in p["names"].items():
        eta[name]=next(i for i,(lab,kids) in enumerate(nodes) if lab==op and
                       (op!="F" or name==f"F{kids[0]}"))
    graph=dict(nodes=nodes,root=top,names=eta)
    same(domain.render(graph),text,"witness")
    return graph


def premises(p,k):
    pos=[rows for sign,_,rows in p["traces"] if sign]
    neg=[rows for sign,_,rows in p["traces"] if not sign]
    check(neg and pos,"two classes")
    if k=="P-safe":
        found={row[2]+row[8] for rows in pos for row in rows}
        check({"00","01","10"}<=found,"binary exclusions")
        return sorted(found)
    if k in ("RA","RR"):
        check(all(j==0 for _,j,_ in p["traces"]) and set(p["ops"])=={"F","G","And","Neg"},"cycle algebra")
        i=1 if k=="RA" else 2
        def project(t): return sorted(set(s[:i]+s[i+1:] for s in t))
        for a,x in enumerate(pos):
            if x[0]!="000" or k=="RR" and any(s[2]=="1" for s in x): continue
            for b,y in enumerate(neg):
                if y[0]=="000" and project(x)==project(y):
                    return dict(positive=a+1,negative=b+1,omit=i,projection=project(x))
        raise ValueError("missing indistinguishable pair")
    if k=="Voting":
        check("X" not in p["ops"] and p["n"]==10,"voting alphabet")
        # Evaluate the 30 fixed algebraic exclusions without any learner.
        def test(i,t,j,rows):
            if t=="GF": return any(s[i]=="1" for s in rows[j:])
            return all(s[i]==t for s in rows)
        return [[next(h for h,(sign,j,rows) in enumerate(p["traces"]) if sign!=test(i,t,j,rows))
                 for t in ["1","0","GF"]] for i in range(10)]
    if k in ("Weak-A","Weak-C"):
        def original(rows):
            return all(s[0]=="0" or s[1]=="1" and (k=="Weak-A" or s[2]=="1") for s in rows)
        fail=next(i for i,(sign,_,rows) in enumerate(p["traces"]) if original(rows)!=sign)
        if k=="Weak-C":
            check(all(all(s[0]=="0" or s[1]=="1" for s in rows)==sign for sign,_,rows in p["traces"]),"absorption")
        return dict(failedOriginal=fail,absorption=k=="Weak-C")
    check(k=="P-live","unknown group")
    return "independent nonempty literal cones"


def inventory(kit,out):
    out.mkdir()
    data=ROOT/"datasets"
    with (kit/"reference138/reference.csv").open() as f:
        refs={r["task"]:r for r in csv.DictReader(f)}
    with (data/"benchmark/manifest.csv").open() as f:
        rows=list(csv.DictReader(f))
    report,plain={},{}
    groups=Counter()
    blocks={}
    for row in rows:
        name=row["task"]
        src=data/"original"/name
        check(not src.is_symlink() and src.resolve().is_relative_to(data/"original"),"path")
        value=sha(src.read_bytes())
        same(value,row["original_sha256"],name)
        if row["category"]=="plain":
            plain[name]=value
            continue
        ref=refs[name]
        raw,trace,p=frontend.load(src)
        same(p,read_bytes(raw,trace),"two source parses")
        a=domain.allocate(p,p["B"])
        same([a["effective"],p["n"],p["q"],value],
             [int(ref["B"]),int(ref["AP"]),int(ref["original_operator_limit"]),ref["original_sha256"]],"metadata")
        same(scope(p,p["B"])[0],a["effective"],"scope")
        fragment=trace.split(b"---",5)[5].strip()
        blocks[sha(fragment)]=fragment.decode()
        k=ref["family"]
        groups[k]+=1
        g=witness(ref["witness"],p)
        r=domain.verify(p,a,g,"atlas-release",True)
        z=verify_graph(p,p["B"],g)
        same(r,dict(z,gains=[u if d=="MAX" else -u for u,d in zip(z["objective"],z["directions"])]),"source checks")
        # Third interpretation, L4 on the root projection with ids preserved.
        ix={v:h for h,v in enumerate(i for i,on in enumerate(z["mask"]) if on)}
        graph=[[lab,*[ix[j] for j in ys]] for i,(lab,ys) in enumerate(g["nodes"]) if i in ix]
        bind={key:ix[v] for key,v in g["names"].items()}
        req=out/(value+".json")
        req.write_bytes(raw)
        good,correct,v,b=Source(req,trace).evaluate(graph,bind)
        check(good and correct and all(z["samples"]) and z["structural"],"three interpretations",name)
        pre=[int(ref["max_retained_pairs"])] if ref["max_retained_pairs"] else []
        same([v,z["objective"],z["operatorAll"],b],[pre+[int(ref["min_reachable_nodes"])],
             pre+[int(ref["witness_edges"])],int(ref["witness_operators"]),r["binaryReach"]],"accounting")
        check(r["Eall"]==r["Vreach"]-1+int(k=="Weak-C") and r["Ereach"]==r["Eall"],"edge bound")
        counts=Counter(t[0] for t in p["traces"])
        same([counts[True],counts[False]],[int(ref["positives"]),int(ref["negatives"])],"sample counts")
        report[name]=dict(sourceHash=value,block=sha(fragment),ops=p["ops"],population=a,
                          budget=p["budget"],q=p["q"],schema=p["names"],witness=g,release=r,
                          L4=v,premises=premises(p,k),family=k,positives=counts[True],negatives=counts[False])
    check(set(report)==set(refs) and len(rows)==623 and len(plain)==485 and len(blocks)==9,"inventory",len(blocks))
    for fn,x in [("constrained",report),("plain-hashes",plain),("blocks",blocks)]:
        (out/(fn+".json")).write_text(json.dumps(x,sort_keys=True,indent=2)+"\n")
    return dict(count=len(rows),constrained=len(report),classes=dict(groups),blocks=len(blocks),
                positives=sum(r["positives"] for r in report.values()),negatives=sum(r["negatives"] for r in report.values()),
                originalsDispatched=0)
