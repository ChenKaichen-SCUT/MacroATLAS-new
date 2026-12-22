"""Collect measured data only. The separate certificate checker decides validity."""
import sys,json,hashlib
from pathlib import Path
from collections import Counter


def read(path):
    return json.loads(path.read_bytes())


def lines(path):
    return [json.loads(s) for s in path.read_text().splitlines()]


def capture(d):
    result=read(d/"result.json")
    assert result["engine"]=="macro" and not result["fallback"]
    assert not result.get("uncovered")
    fields="status budget B domain effectiveScope objective gains directions actualCalls controlCalls scopeSequence certificate elapsedNs compileNs solveNs translateNs verifyNs operatorAll binaryAll binaryReach Eall"
    item={k:result.get(k) for k in fields.split()}
    item["private"]=[v["length"] for v in result.get("regions",{}).get("unary",[]) if v["private"]]
    qs=sorted((q for path in d.glob("scope-*/*/queries.jsonl") for q in lines(path)),key=lambda q:q["call"])
    assert [q["call"] for q in qs]==list(range(1,result["actualCalls"]+1))
    item["rounds"]=[]
    item["modelBytes"]=0
    item["peakGates"]=None if result["protocol"]=="release-r6.2" else 0
    for q in qs:
        data=(d/q["model"]).read_bytes()
        assert hashlib.sha256(data).hexdigest()==q["modelHash"]
        assert len(data)==q["layout"]["bytes"]
        item["modelBytes"]+=len(data)
        if item["peakGates"] is not None:item["peakGates"]=max(item["peakGates"],q["layout"]["gates"])
    for scope in result["scopes"]:
        for step in scope["rounds"]:
            group=qs[step["firstCall"]-1:step["lastCall"]]
            assert len(group)==step["actualCalls"]
            row={k:v for k,v in step.items() if k!="candidate"}
            row["calls"]=[dict(call=q["call"],query=q["query"]["kind"],status=q["status"],
                       warm=q["catalogHit"],**{k:q["layout"].get(k) for k in
                            ["portInputs","inputs","gates","bytes","temporalGates","symbolicProfiles"]}) for q in group]
            item["rounds"].append(row)
    return item


def main(root,path):
    micro={f.stem:capture(root/"micro"/f.stem) for f in sorted((root/"micro/audit").glob("*.json"))}
    robots={name:capture(root/"robots"/name) for name in ("RA","RR")}
    challenges={name:capture(root/"B"/name) for name in ("conditional","alias","empty-lock","inherit")}
    scalar={name:capture(root/"scalars"/name) for name in ("path","large","empty")}
    c=capture(root/"C/forward")
    assert len(micro)==35 and all(
        read(root/"micro/audit"/(name+".json"))["check"]["proofLevel"]==
        ("conditional-on-decisions" if name=="sentinel" else "source-enumerated") for name in micro)
    assert micro["sentinel"]["effectiveScope"]==4097 and len(micro["sentinel"]["rounds"])==1
    replays=read(root/"C/replay.json")
    expected={(tag,q["call"],q["modelHash"]) for tag in robots
              for f in (root/"robots"/tag).glob("scope-*/*/queries.jsonl") for q in lines(f) if q["status"]=="UNSAT"}
    assert len(replays)==len(expected)>0
    assert {(r["case"],r["call"],r["hash"]) for r in replays if r["result"]["status"]=="UNSAT"}==expected
    for tag,case in robots.items():
        case["solveWallNs"]=read(root/"robots"/("solve-"+tag+".command.json"))["wallNs"]
        case["offlineVerifyWallNs"]=read(root/"C/offline"/("verify-"+tag+".command.json"))["wallNs"]
        case["maxima"]={k:max(x["preflight"][k] for x in case["rounds"]) for k in ("m","b","w","estimatedPorts","matrixBytes")}
    counts=Counter(step["method"] for task in micro.values() for step in task["rounds"])
    catalog=lines(root/"catalogs")
    assert len(catalog)==20 and all(x["warm"]==x["duplicates"]==0 for x in catalog)
    assert "Macro exhaustive circuits 168 333" in (root/"cells").read_text()
    assert "source-only 168 cells 333 nestedTransitions" in (root/"g0/compare_source").read_text()
    mutants=(root/"attacks-ok").read_text().count(" positive ")
    failed=(root/"fail").read_text().count(" rejected ")
    assert (mutants,failed)==(40,25)
    old=lines(root/"g0/catalog_probe")
    assert len(old)==5
    for x in old:
        y,=[r for r in catalog if r["tag"]==x["case"] and r["first"]==r["sample"]=="on"]
        assert y["counts"]==[x[k] for k in ("raw","first","all8","second")]
        assert y["cold"]+y["literals"]==x["referenceDistinctTables"]
    obj=dict(micro=micro,microCalls=sum(t["actualCalls"] for t in micro.values()),methods=counts,robots=robots,
             challenges=challenges,scalar=scalar,forward=c,replayed=len(replays),mutants=mutants,
             incompleteAndForgeries=failed,baseline=old,catalogs=catalog,encodingOnly=lines(root/"sizes"))
    print(len(micro),"micro",obj["microCalls"],counts,"robot negatives",len(replays))
    path.write_text(json.dumps(obj,indent=1,sort_keys=True)+"\n")


if __name__=="__main__":main(*map(Path,sys.argv[1:]))
