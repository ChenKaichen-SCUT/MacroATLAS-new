"""Use only the independent predicate, with either disk or isolated injected bytes."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from independent import external,read,parse_segment,compare,extend,inputs,decode,universe,rows,sha,raw

def mismatch(check,kind):
    try:check()
    except AssertionError as err:
        diff=err.args[0]
        assert diff[kind],diff
        return diff
    raise AssertionError("undetected "+kind)

def negative(kit,out,live=None):
    record={}
    for name in ("V01","V02"):
        p=external(kit/"examples"/(name+".trace"))
        stats,graphs=universe(p)
        meta=read(out/(name+".json"))
        seg=(out/(name+".cnf")).read_bytes()
        ids,formula=parse_segment(seg,1,meta["high"],meta["count"])
        q=dict(m=1,after=None,incumbent=None,locks=[],threshold=None)
        def run(f):return compare(p,graphs,1,ids,f,q)
        assert meta["oldRebuildEqual"] and run(formula[:-1])["accepted"]==2
        diff=mismatch(lambda:run(formula),"missing")
        accepted=extend(formula,ids)
        assert len(accepted)==1
        graph=decode(p,1,list(inputs(p,1)),next(iter(accepted)))
        _,z,g,_,ok=next(x for x in graphs if x[0]==graph)
        assert ok and graph["nodes"][graph["root"]][0]=="G"
        record[name]=dict(injected=sha(seg),ordinaryRebuild=True,remainingGraph=graph,
                          damagedGain=g,trueGain=stats[-1]["gains"],difference=diff)
        assert (g==stats[-1]["gains"])==(name=="V02")
    if live:
        for name in ("V01","A06","locks"):
            root=live/name
            r=read(root/"result.json")
            p=external(live.parent/"requests"/(name+".trace"))
            stats,graphs=universe(p)
            m=r["steps"][0]["m"]
            sd=root/f"step-1-{m}"
            events=rows(root/"events.jsonl")
            head=events[0]["header"]
            ids,formula=parse_segment((sd/"1.cnf").read_bytes(),1,head[10],head[11])
            qs=rows(sd/"queries.jsonl")
            q=qs[0]["query"]
            def run(f):return compare(p,graphs,m,ids,f,q)
            assert run(formula)["accepted"]
            if name=="V01":
                record["falseUNSAT"]=mismatch(lambda:run(formula+[(-1,)]),"missing")
                assert run(formula+[(1,-1)])==run(formula)
                record["redundant"]="same projection set"
            elif name=="A06":
                mapping=read(sd/"manifest.json")["inputs"]
                swap={v:mapping[(k.replace("/l/","/r/") if "/l/" in k else k.replace("/r/","/l/"))] for k,v in mapping.items()}
                flipped=[tuple((1 if x>0 else -1)*swap.get(abs(x),abs(x)) for x in clause) for clause in formula]
                record["roles"]=mismatch(lambda:run(flipped),"missing")
                for i in reversed(range(len(formula))):
                    row=formula[i]
                    if len(row)!=1 or abs(row[0])==1:continue
                    relaxed=formula[:i]+formula[i+1:]
                    extra=extend(relaxed,ids)-extend(formula,ids)
                    if extra and any(g[0]==decode(p,m,list(inputs(p,m)),word) and not g[1]["structural"] and all(g[1]["samples"])
                                     for word in extra for g in graphs):
                        record["unitRemoval"]=dict(index=i+1,diff=mismatch(lambda:run(relaxed),"extra"))
                        break
                assert "unitRemoval" in record
            else:
                for row in qs:
                    q=row["query"]
                    if row["action"]!="ASK" or q["kind"]!="LEVEL":continue
                    joined=formula[:]
                    for event in events[::2]:
                        h=event["header"]
                        if h[0]=="ASK" and h[6]==row["call"]:break
                        if h[0]=="APPEND":
                            joined.extend(parse_segment((root/event["payload"]).read_bytes(),h[9],h[10],h[11])[1])
                    ls=row["assumptions"]
                    run(joined+[(x,) for x in ls])
                    changed=joined+[(x,) for x in ls[:-1]]+[(-ls[-1],)]
                    record["threshold"]=mismatch(lambda:run(changed),"missing" if row["candidate"] else "extra")
                    break
                assert "threshold" in record
    (out/"negative.json").write_bytes(raw(record))
    print("detected",sorted(record))

if __name__=="__main__":
    if not __debug__ or not sys.flags.isolated:raise RuntimeError("isolate")
    negative(*map(Path,sys.argv[1:]))
