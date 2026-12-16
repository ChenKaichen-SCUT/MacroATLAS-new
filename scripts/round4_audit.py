"""Isolated archive auditor. Copy with verify_source_certificate.py to an empty directory."""
from collections import Counter
from functools import lru_cache
from pathlib import Path
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import verify_source_certificate as v


def store(p,x):
    p.write_bytes((json.dumps(x,ensure_ascii=False,indent=2)+"\n").encode())


def independent(root,out,old,v1,r2,r3,kit,before):
    out.mkdir()
    hist={}
    for case in ("P1","P6","T19","T20","GB1","GB2","GB3","RH1","RH2","MIX"):
        is3=case.startswith(("P","T"))
        req=(r3 if is3 else kit)/"cases"/(case+".json")
        hist[case]=v.history(v.Source(req),old/("before-"+case) if is3 else before/(case+"-macro-guided-on"))
    store(out/"refutations.json",hist)
    records={}
    errors={}
    counts=Counter()
    engines=Counter()
    status=Counter()
    seen={}
    @lru_cache(8)
    def complete(key):
        return list(seen[key].enumerate())

    def inspect(req,folder,payload):
        r=v.read(folder/"result.json")
        if r["status"] in ("UNSUPPORTED","INVALID_INPUT"):
            return v.verify(req,folder,payload=payload)
        s=v.Source(req,payload)
        key=s.request,s.trace
        seen[key]=s
        return v.verify(req,folder,payload=payload,pool=complete(key))

    def check(path,authority=None):
        tag=path.relative_to(root).as_posix()
        try:
            req=path/"request.json"
            payload=(path/"input.trace").read_bytes()
            r=v.read(path/"result.json")
            if authority is not None:
                req=authority[req.read_bytes()]
                v.same(payload==(req.parent/json.loads(req.read_bytes())["trace"]).read_bytes(),True,"external input")
            if r["status"]=="TIMEOUT" or not (path/"command.json").exists():
                v.need(authority is None and r["status"] in ("TIMEOUT","INVALID_INPUT") and
                       not r.get("rounds") and not r.get("certificate") and not r.get("verified")
                       and not (path/"source-proof.json").exists(),"failure isolation")
                if r["status"]=="INVALID_INPUT":
                    v.need(not r["solverCalls"] and not list(path.glob("round-*")) and
                           r["diagnostic"].startswith(("guided/reuse","use --b")),"option rejection")
                data=dict(dispatchFailure=r["status"])
            else:
                data=inspect(req,path,payload)
            counts.update({k:int(x) for k,x in data.items() if type(x) in (bool,int)})
            engines[r["engine"]]+=1
            status[r["status"]]+=1
            records[tag]=dict(status=r["status"],certificate=r.get("certificate"),
                              engine=r["engine"],request=v.sha(req.read_bytes()),trace=v.sha(payload),**data)
        except Exception as err:
            errors[tag]=str(err)[:600]
            if len(errors)<=8:
                print(tag,str(err)[:180],flush=True)

    matrices={}
    checked=set()
    for name,expected,external in (("legacy/v1",241,v1),("legacy/r2",327,r2),("legacy/new",370,r3),
                                    ("r4/run",385,kit),("study/run",None,None)):
        index={q.read_bytes():q for q in (external/"cases").glob("*.json")} if external else None
        dirs=sorted(q.parent for q in (root/name).rglob("request.json") if q.with_name("result.json").exists())
        v.same(len(dirs),expected or len(v.read(root/"study/report.json")),"call count "+name)
        for d in dirs:
            check(d,index)
        matrices[name]=len(dirs)
        checked.update(dirs)
        print(name,len(dirs),len(errors),flush=True)
    legacy=root/"legacy"
    for req in sorted(legacy.rglob("request.json")):
        if req.parent not in checked and req.with_name("result.json").exists():
            check(req.parent)
    # CLI and ExperimentMain take traces with implicit size. Rq1TinyMain takes
    # the original objective vector. Both expose the real engine artifacts.
    routes={}
    for proof in sorted(legacy.rglob("bound-proof.json")):
        d=proof.parent
        if (d/"request.json").exists():
            v.need(d.relative_to(root).as_posix() in records or d.relative_to(root).as_posix() in errors,"orphan",d)
            continue
        name=d.name.split("-")[0]
        src=r2/"cases"/(name+".json")
        if not d.name.endswith("-tiny-main"):
            generated=out/(d.name+".json")
            store(generated,{k:y for k,y in v.read(src).items() if k in ("schema","B","trace")})
            src=generated
        s=v.Source(src,(r2/"cases"/(name+".trace")).read_bytes())
        a=v.read(d/"analysis.json")
        r={"engine":"macro","fallback":False,**v.read(d/("engine.json" if (d/"engine.json").exists() else "result.json"))}
        facts=v.closure(s,a["derivations"])
        v.check_syntax(s,a,False)
        v.translation(s,a,False)
        models=v.search(s,d,r,a,facts,list(s.enumerate()))
        routes[d.name]=dict(decisions=models,objective=r.get("objective"),status=r["status"])
    v.same(len(routes),6,"guided routes")
    for folder in (root/"faults").iterdir():
        if (folder/"result.json").exists():
            r=v.read(folder/"result.json")
            v.need(r["status"] in ("ERROR","UNKNOWN","TIMEOUT","VERIFICATION_FAILED") and
                   not r.get("verified") and not r.get("certificate"),"interruption",folder.name)
    store(out/"records.json",records)
    store(out/"errors.json",errors)
    stats=dict(calls=matrices,status=status,engines=engines,totals=counts,extraGuided=routes,
               distinctSources=len(seen),failures=len(errors))
    store(out/"summary.json",stats)
    print(json.dumps(stats))
    v.need(not errors,"unverified cases",len(errors))
    v.need(counts["sourceTransformation"]==counts["exhaustiveOptimum"],"partial finite coverage")


if __name__=="__main__":
    independent(*map(Path,sys.argv[1:]))
