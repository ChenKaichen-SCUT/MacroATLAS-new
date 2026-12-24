"""Isolated external source and real segment oracle. No circuit or SAT imports."""
from pathlib import Path
import sys,json,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"scripts"))
from audit5 import source as S

def sha(b): return hashlib.sha256(b).hexdigest()
def raw(x): return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()
def parse(b):return json.loads(b,object_pairs_hook=S.unique)
def read(path):return parse(path.read_bytes())
def rows(path):return [parse(x) for x in path.read_bytes().splitlines()]
def same(a,b):assert raw(a)==raw(b),(a,b)

def external(path):
    trace=path.read_bytes()
    if path.suffix!=".trace":
        return S.read(path)
    pos,neg,_,cap,*_=trace.decode().split("---",5)
    n=len(next(x for x in (pos+"\n"+neg).splitlines() if x.strip()).split("::")[0].split(";")[0].split(","))
    d=cap.strip()
    q=int(d[1:-1]) if d.startswith("[") else 2**int(d)-1
    return S.read_bytes(json.dumps(dict(schema=1,trace=path.name,B=n+q)).encode(),trace)

def universe(p,s=None):
    s=s or p["B"]
    n=p["n"]
    B,_=S.scope(p,s)
    graphs=[]
    for graph in S.enumerate_graphs(p,s):
        z=S.verify_graph(p,s,graph)
        g=list(S.gains(z["objective"],z["directions"]))
        m=len(graph["nodes"])-n
        graphs.append((graph,z,g,m,z["structural"] and all(z["samples"])))
    stats=[]
    for m in range(B-n+1):
        pool=[x for x in graphs if x[3]<=m]
        ok=[x for x in pool if x[4]]
        win=max(ok,key=lambda x:x[2],default=None)
        minima=[min((x[1][k] for x in ok),default=None) for k in ("APused","binaryAll","operatorAll","Eall")]
        minima.extend(min((x[1][k]-x[1][l] for x in ok),default=None)
                      for k,l in (("Eall","operatorAll"),("operatorAll","binaryAll")))
        stats.append(dict(m=m,topologies=len(pool),hard=sum(int(x[1]["structural"]) for x in pool),
                          samples=sum(all(x[1]["samples"]) for x in pool),feasible=len(ok),
                          gains=win and win[2],objective=win and win[1]["objective"],
                          directions=win and win[1]["directions"],minLBMEDU=minima))
    return stats,graphs

def inputs(p,m):
    n=p["n"]
    operators=range(n,n+m)
    for i in operators:
        for op in p["ops"]: yield f"label/{i}/{op}"
    for i in operators:
        for side in "lr":
            if side=="r" and not S.BINARY.intersection(p["ops"]):continue
            if not p["ops"]:continue
            for j in range(i):yield f"port/{i}/{side}/{j}"
    for i in range(n+m):yield f"root/{i}"
    names,base=S.declaration_types(p)
    for key in [*(x for x in names if x==base[x]),*p["optional"]]:
        for i in operators:yield f"identity/{key}/{i}"

def encode(p,graph,names):
    positive={f'root/{graph["root"]}'}
    for i,(op,args) in enumerate(graph["nodes"]):
        if args:positive.add(f"label/{i}/{op}")
        for role,j in zip("lr",args):positive.add(f"port/{i}/{role}/{j}")
    bases=S.declaration_types(p)[1]
    for key,i in graph["names"].items():
        if i is not None and bases.get(key,key)==key:positive.add(f"identity/{key}/{i}")
    assert positive<=set(names),positive-set(names)
    return sum(1<<i for i,k in enumerate(names) if k in positive)

def decode(p,m,names,word):
    true={key for i,key in enumerate(names) if word>>i&1}
    n=p["n"]
    nodes=[[f"x{i}",[]] for i in range(n)]
    for i in range(n,n+m):
        labels=[op for op in p["ops"] if f"label/{i}/{op}" in true]
        if labels:
            op,=labels
            args=[]
            for side in ("lr" if op in S.BINARY else "l"):
                j,=[x for x in range(i) if f"port/{i}/{side}/{x}" in true]
                args.append(j)
            nodes.append([op,args])
    root,=[i for i in range(len(nodes)) if f"root/{i}" in true]
    types,bases=S.declaration_types(p)
    eta={k:next((i for i in range(n,len(nodes)) if f"identity/{bases.get(k,k)}/{i}" in true),None)
         for k in types|p["optional"]}
    graph=dict(nodes=nodes,root=root,names=eta)
    assert encode(p,graph,names)==word
    return graph

def predicate(x,q):
    graph,z,g,m,ok=x
    b=q.get("layer")
    if b and (g[0]<b["t"] or b["cap"] is not None and z["Eall"]>b["cap"]):return False
    i=len(q["locks"])
    return (ok and m<=q["m"] and (q["after"] is None or m>q["after"])
            and (q["incumbent"] is None or g>q["incumbent"])
            and g[:i]==q["locks"] and (q["threshold"] is None or g[i]>=q["threshold"]))

def dpll(formula,values):
    while True:
        unit=None
        for row in formula:
            if any(x in values for x in row):continue
            rest=[x for x in row if -x not in values]
            if not rest:return False
            if len(rest)==1:
                unit=rest[0]
                break
            guess=rest[0]
        else:
            if all(any(x in values for x in row) for row in formula):return True
            return any(dpll(formula,values|{lit}) for lit in (guess,-guess))
        values.add(unit)

def extend(formula,ids,words=None):
    """Each bit is an assignment. Compute forced signs from clauses alone."""
    width=(1<<len(ids)) if words is None else len(words)
    mask=(1<<width)-1
    val={}
    for j,k in enumerate(ids):
        v=(mask^(mask//((1<<(1<<j))+1))) if words is None else sum(((w>>j)&1)<<i for i,w in enumerate(words))
        val[k],val[-k]=v,mask^v
    def get(k):return val.get(k,0)
    alive=mask
    while True:
        changed=False
        for row in formula:
            prefix=[alive]
            for x in row:prefix.append(prefix[-1]&get(-x))
            alive&=~prefix.pop()
            tail=alive
            for x,left in zip(reversed(row),reversed(prefix)):
                v=tail&left&~get(x)
                if v:
                    val[x]=v|get(x)
                    changed=True
                tail&=get(-x)
        if not changed:break
    undecided=0
    for row in formula:
        missing=alive
        for x in row:missing&=~get(x)
        undecided|=missing
    while undecided:
        bit=undecided&-undecided
        if not dpll(formula,{k for k,v in val.items() if bit&v}):alive^=bit
        undecided^=bit
    result=set()
    while alive:
        bit=alive&-alive
        j=bit.bit_length()-1
        result.add(j if words is None else words[j])
        alive^=bit
    return result

def compare(p,graphs,m,ids,formula,q,force=False):
    names=list(inputs(p,m))
    table={encode(p,x[0],names):x for x in graphs if x[3]<=m}
    assert len(table)==sum(x[3]<=m for x in graphs)
    expected={k for k,x in table.items() if predicate(x,q)}
    full=len(ids)<=19 and not force
    accepted=extend(formula,ids,None if full else list(table))
    def witness(w):
        if w in table:return table[w][0]
        return [k for i,k in enumerate(names) if w>>i&1]
    if expected!=accepted:
        raise AssertionError(dict(query=q,missing=[witness(k) for k in sorted(expected-accepted)[:1]],
                                  extra=[witness(k) for k in sorted(accepted-expected)[:1]]))
    for word in accepted:
        graph=decode(p,m,names,word)
        z=S.verify_graph(p,p["B"],graph)
        same(graph,table[word][0])
        same(z,table[word][1])
        assert predicate(table[word],q)
    return dict(full=full,inputs=len(ids),assignments=2**len(ids) if full else len(table),
                accepted=len(accepted),setHash=sha(raw(sorted(accepted))))

def parse_segment(b,start,high,count):
    assert b.endswith(b"\n") and 0<start<=high
    lines=b[:-1].split(b"\n")
    projection=None
    if start==1:
        line=lines.pop(0)
        projection=list(map(int,line.split()))
        assert projection==sorted(set(projection)) and all(1<i<=high for i in projection)
        assert line==" ".join(map(str,projection)).encode()
    assert len(lines)==count>0
    formula=[]
    for line in lines:
        *args,zero=map(int,line.split())
        assert args and not zero and all(0<abs(i)<=high for i in args)
        assert line==(" ".join(map(str,args))+" 0").encode()
        formula.append(tuple(args))
    return projection,formula

def close_query(p,graphs,m,ids,formula,row,returned):
    literals=row["assumptions"]
    assert all(type(x) is int and 0<abs(x)<=row["cursor"] for x in literals)
    joined=formula+[(x,) for x in literals]
    b=(f'p cnf {row["cursor"]} {len(joined)}\n'+"".join(" ".join(map(str,x))+" 0\n" for x in joined)).encode()
    result=compare(p,graphs,m,ids,joined,row["query"])
    assert bool(result["accepted"])==(row["status"]=="SAT")
    if returned:
        assert returned["status"]==row["status"]
        bits=returned["assignment"]
        if row["status"]=="SAT":
            assert all(type(x) is int for x in bits) and list(map(abs,bits))==ids
            word=sum((x>0)<<i for i,x in enumerate(bits))
            assert extend(joined,ids,[word])=={word}
            same(decode(p,m,list(inputs(p,m)),word),row["candidate"]["witness"])
        else:assert bits==[]
    return result|dict(dimacs=sha(b),clauses=len(joined),query=row["query"],action=row["action"],call=row["call"])

def replay(p,stats,graphs,run):
    r=read(run/"result.json")
    log=rows(run/"events.jsonl")
    at=call=0
    record=[]
    past=None
    rid=sha(raw([p["sourceHash"],p["requestHash"],read(run/"command.json")]))
    for index,step in enumerate(r["steps"],1):
        m=step["m"]
        sd=run/f"step-{index}-{m}"
        info=read(sd/"manifest.json")
        sid=info.pop("sessionId")
        assert sid==sha(raw(info))
        chain=base=info["baseHash"]
        assert m==(past["m"]+1 if past else step["M_lb"])
        ids=None
        high=0
        formula=[]
        segments=[]
        def exchange(op,row=None):
            nonlocal high,ids,at,call,chain
            start,stop=log[at:at+2]
            assert start["event"]=="START" and stop["event"]=="RETURN"
            seq=at//2+1
            at+=2
            head=start["header"]
            grow=op in ("BEGIN","APPEND")
            if grow:
                file=sd/f"{seq}.cnf"
                assert file.relative_to(run).as_posix()==start["payload"]
                b=file.read_bytes()
                new=head[10]
                proj,clauses=parse_segment(b,high+1,new,head[11])
                if ids is None:
                    ids=proj
                    same(sorted(info["inputs"],key=info["inputs"].get),list(inputs(p,m)))
                    same(sorted(info["inputs"].values()),ids)
                    assert sha(b)==base
                formula.extend(clauses)
                segments.append(dict(sequence=seq,digest=sha(b),length=len(b),count=len(clauses),low=high+1,high=new))
            elif row:
                call+=1
                b=" ".join([sha(raw(row["query"])),*map(str,row["assumptions"])]).encode()
                assert row["call"]==call and b.decode()==start["payload"]
            else:b=b""
            same(head,[op,rid,sid,index,m,seq,call if row else 0,base,chain,high+1 if grow else 0,
                       new if grow else high,len(clauses) if grow else 0,sha(b),start["budgetMs"]])
            assert stop["reply"]==sha((" ".join(map(str,head))+" "+str(len(b))).encode())
            if grow:high=new
            if op=="APPEND":chain=sha((chain+sha(b)).encode())
            return stop
        initial=exchange("BEGIN")
        conflict=initial["status"]=="LOAD_CONFLICT"
        if conflict:
            assert 0<initial["index"]<=len(formula) and not stats[m]["feasible"]
        baseq=dict(layer=None,kind="FEASIBLE",step=index,m=m,after=None,incumbent=None,locks=[],threshold=None)
        whole=compare(p,graphs,m,ids,formula,baseq)
        queries=[]
        best=None
        old=past and past["gains"]
        history=rows(sd/"queries.jsonl")
        for i,row in enumerate(history):
            q=row["query"]
            if at<len(log) and log[at]["header"][0]=="APPEND":exchange("APPEND")
            assert high==row["cursor"] and chain==row["chain"]
            if best is None:
                expected=baseq.copy() if not past else baseq|dict(kind="DELTA" if old else "EXTEND",after=m-1,incumbent=old)
                if q["layer"]:
                    assert q["layer"]["base"]==expected["kind"]
                    expected.update(kind="CAPPED" if q["layer"]["cap"] is not None else "REWARD",layer=q["layer"])
                same(expected,q)
            else:
                assert best is not None
                rank=len(q["locks"])
                same(q,baseq|dict(kind="LEVEL",locks=best[:rank],threshold=q["threshold"]))
                assert best[rank]<q["threshold"]
            answer=exchange("ASK",row) if row["action"]=="ASK" else None
            if row["action"]=="REUSE":
                prev=history[row["reference"]-1]
                assert 0<row["reference"]<=i
                same(q,prev["query"])
                same(row["candidate"],prev["candidate"])
            elif row["action"]=="FALSE":assert -1 in row["assumptions"]
            elif not answer:assert conflict and row["action"]=="LOAD_CONFLICT"
            queries.append(close_query(p,graphs,m,ids,formula,row,answer))
            if row["candidate"]:
                best=row["candidate"]["values"]["gains"]
        assert history
        exchange("END")
        same(step["gains"],stats[m]["gains"])
        same(step["gains"],best or old)
        if "kBefore" in step:
            prior=past["kAfter"] if past else step["M_lb"]-1
            assert step["kBefore"]==prior and step["kAfter"]==(prior if best or old else m)
            assert all(not s["feasible"] for s in stats[:step["kAfter"]+1])
            for area in [*(x["region"] for x in history),step["outside"]]:
                for _,z,g,size,ok in graphs:
                    if ok and size>=area["h"]:
                        assert z["Eall"]>=area["edge"]
                        if "conditional" in area:assert g<=area["upper"]
                        else:assert all(b is None or x<=b for x,b in zip(g,area["upper"],strict=True))
        record.append(dict(m=m,segments=segments,base=whole,questions=queries))
        past=step
    assert at==len(log) and call==r["actualCalls"]
    for key in ("gains","objective","directions"):same(r[key],stats[-1][key])
    assert r["status"]==("OPTIMAL" if stats[-1]["feasible"] else "UNSAT")
    return record

def inspect(req,run=None):
    p=external(req)
    stats,graphs=universe(p)
    if run is not None:
        if req.suffix==".trace":assert (run/"input.trace").read_bytes()==req.read_bytes()
        questions=replay(p,stats,graphs,run)
    else:questions=[]
    return dict(prefixes=stats,actual=questions)

def check_manual(results,doc):
    assert {c["id"] for c in doc["cases"]}==set(results) and len(results)==27
    for c in doc["cases"]:
        win=results[c["id"]]["prefixes"][-1]
        assert c["expected_status"]==("OPTIMAL" if win["feasible"] else "UNSAT"),c
        for k in ("objective","directions","gains"):same(c.get(k),win[k])

if __name__=="__main__":
    if not __debug__ or not sys.flags.isolated: raise RuntimeError("requires python3 -I -B")
    incoming=read(Path(sys.argv[1]))
    results={k:inspect(Path(req),Path(run) if run else None) for k,(req,run) in incoming.items()}
    if len(sys.argv)>3:check_manual(results,read(Path(sys.argv[3])))
    assert not any(k.startswith("release") or k.startswith("audit5.") and k!="audit5.source" for k in sys.modules)
    Path(sys.argv[2]).write_bytes(raw(results))
    print("isolated",len(results),"requests",sum(len(x["actual"]) for x in results.values()),"actual prefixes")
