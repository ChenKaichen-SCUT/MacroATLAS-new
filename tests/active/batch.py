"""External, bounded validation client. Fixtures and expected values never go into options."""
from pathlib import Path
from contextlib import ExitStack
from unittest.mock import patch
import sys,json,time,builtins
from audit5.certificate import verify
from audit5.model import read
from release.search import solve,Alloy
from audit5 import active


def options(**changes):
    o=dict(semantics="atlas-release",engine="macro",scopePolicy="final-scope",b=None,
           firstQuotient="on",sampleQuotient="on",search="guided",reuse="both",
           stopRule="enhanced",stride=1,smtSession="fresh",blockWidth="narrow",
           timeCircuit="classic",expected=False,findAny=False,materialization="progressive")
    if changes.get("search","guided")!="guided":
        o.update(reuse="off",stopRule="classic")
    o.update(changes)
    return o


def save(path,value):
    path.write_text(json.dumps(value,sort_keys=True,indent=1)+"\n")


def additional(inputs,kit):
    def make(name,q,ops,src,pos="1::0",neg="0::0",**kw):
        (inputs/(name+".trace")).write_text(
            f"{pos}\n---\n{neg}\n---\n{ops}\n---\n[{q}]\n---\n\n---\n{src}\n")
        save(inputs/(name+".json"),dict(schema=1,B=q+1,trace=name+".trace",**kw))
    def resize(name,key,q):
        source=kit/"cases"/(key+".json")
        d=read(source)
        data=source.with_suffix(".trace").read_text().replace(f'[{d["B"]-1}]',f'[{q}]')
        (inputs/(name+".trace")).write_text(data)
        save(inputs/(name+".json"),dict(d,B=q+1,trace=name+".trace"))
    resize("sentinel","ties",4096)
    resize("across","json-count",4)
    resize("K-step","b-only",1)
    make("later",3,"F","fact { #F = 3 }")
    make("static",1,"F,G","fact { root in F root in G }")
    make("wide",3,"F,G","fact { #DAGNode = 4 some root.l.l.l }")
    make("named",1,"F,G","one sig A extends G {} fact {root=A}")
    make("vacant",2,"G,U","fact { no G and (all v:G | no l & r) and root in Until }")
    make("u-chain",4,"F,U","one sig T extends Until {} fact { #Until=2 root in Until root.l=T root.r=T T.r=x0 T.l.l.l=x0 }",
         "0;1::1","0;0::1")
    make("u-block",4,"F,U","one sig T extends Until {} fact { root in Until root.l=T root.r=T T.r=x0 T.l.l.l=x0 }",
         "0;1::1","0;0::1")


def scenarios(inputs,kit):
    cases=kit/"cases"
    refs=read(kit/"baseline/expected.json")
    for tag in refs:
        yield tag,cases/(tag+".json"),options(),refs[tag]["release"]["cells"][-1]["objective"]
    for tag,key,changes,score in [
        ("zero-paper","zero",dict(semantics="atlas-paper-cost"),[0]),
        ("zero-any","zero",dict(findAny=True),[]),
        ("ties-grow","ties",dict(stopRule="classic"),[1]),
        ("expected","late-tie",dict(expected=True),[-1]),
        ("fixed","late",dict(search="fixed",b=0),[0,1]),
        ("hidden0","hidden",dict(search="fixed",b=0),[3]),
        ("full-control","late",dict(search="full",materialization="full"),[1,2]),
        ("adaptive","late",dict(search="adaptive"),[1,2]),
        ("full-search","mixed",dict(search="full"),[0]),
        ("no-reuse","mixed",dict(reuse="off",materialization="full"),[0]),
        ("legacy","mixed",{},[0])]:
        o=options(**changes)
        if tag=="legacy":del o["materialization"]
        yield tag,cases/(key+".json"),o,score
    for tag,key,changes,score in [
        ("first","across",dict(scopePolicy="first-sat"),[2,2]),
        ("final","across",dict(stride=2),[4,4]),
        ("later","later",dict(scopePolicy="first-sat"),[3]),
        ("static","static",{},None),
        ("K-step","K-step",{},[1,1]),
        ("sentinel","sentinel",{},[1]),
        ("vacant","vacant",{},[1]),
        ("named","named",dict(blockWidth="3"),[1]),
        ("wide","wide",dict(blockWidth="3",timeCircuit="profile"),[3]),
        ("u-block","u-block",dict(blockWidth="2"),[5]),("u-chain","u-chain",dict(blockWidth="2"),[5])]:
        yield tag,inputs/(key+".json"),options(**changes),score


def instrument(stack):
    # Record range requests in the two Python paths. Also reject a forced
    # enumeration of this target. This is a size guard, not a peak RSS claim.
    counts={}
    for mod,module in list(sys.modules.items()):
        if not mod.startswith(("release.","audit5.")): continue
        def limited(*args,module=mod):
            r=builtins.range(*args)
            counts[module]=max(counts.get(module,0),len(r))
            assert len(r)<4096,(module,args)
            return r
        stack.enter_context(patch.object(module,"range",limited,create=True))
    stack.enter_context(patch("audit5.certificate.all_graphs",side_effect=AssertionError("large enumeration")))
    stack.enter_context(patch("release.search.tiny",side_effect=AssertionError("large expectation")))
    return counts


def inspect_case(tag,r):
    stages=r["scopes"]
    rounds=stages[-1]["rounds"]
    path=[(s.get("m"),s["b"],s["method"]) for s in rounds]
    if tag in ("late","m-only","b-only","K-step","unsat-sat"):
        assert len(path)==2 and path[0]==(1,0,"FRESH")
        assert path[1]==(1 if tag=="K-step" else 2,int(tag in ("late","b-only","K-step")),
                         "EXTEND" if tag=="unsat-sat" else "IMPROVE"),path
    if tag=="ties-grow":
        assert path==[(1,0,"FRESH"),(2,0,"INHERIT"),(3,0,"INHERIT")]
        assert r["fromCall"]<=rounds[0]["lastCall"]
    if tag=="static": assert r["actualCalls"]==0 and r["certificate"]=="STATIC_UNSAT"
    if tag=="expected":assert r["expectation"]["status"]=="HIT"
    if tag=="fixed":assert r["domain"]=="PREFIX@final-scope"
    if tag=="hidden0":assert r["binaryAll"]==1 and r["binaryReach"]==0
    if tag=="first":assert r["scopeSequence"]==[3]
    if tag=="final":assert r["scopeSequence"]==[5] and path[1][0]==3
    if tag=="later":
        assert r["scopeSequence"]==[3,4] and stages[0]["status"]=="UNSAT" and path[0][-1]=="FRESH"
    if tag=="sentinel":
        assert r["effectiveScope"]==4097 and path==[(1,0,"FRESH")]
        cut=rounds[0]["outside"]
        assert cut["X"]["edge"]==2 and cut["Y"]["reason"]=="EMPTY"
    if tag=="named":assert r["witness"]["nodes"][r["witness"]["root"]][0]=="G"
    if tag in ("u-block","u-chain"):
        g=r["witness"]
        assert g["nodes"][g["root"]]==["Until",[g["names"]["T"]]*2]
        assert g["nodes"][g["names"]["T"]][0]=="Until"
    if tag in ("wide","u-chain"):
        assert any(x["private"] and x["length"]>=2 for x in r["regions"]["unary"]),r
    return path


def main(kit,root,only):
    root.mkdir(exist_ok=True)
    for name in ("config","inputs","audit"):
        (root/name).mkdir(exist_ok=True)
    if not (root/"inputs/u-chain.json").exists():
        with __import__("tempfile").TemporaryDirectory() as tmp:
            additional(Path(tmp),kit)
            for f in Path(tmp).iterdir():
                dest=root/"inputs"/f.name
                if dest.exists(): assert dest.read_bytes()==f.read_bytes()
                else:dest.write_bytes(f.read_bytes())
    jobs=list(scenarios(root/"inputs",kit))
    if only:jobs=[j for j in jobs if j[0] in only]
    assert len(jobs)==(len(only) if only else 35),len(jobs)
    worker=Alloy(root/"worker.log")
    try:
        for tag,request,o,score in jobs:
            path=root/tag
            spec=dict(request=str(request),timeout=120000,options=o)
            cfg=root/"config"/(tag+".json")
            if cfg.exists(): assert read(cfg)==spec
            else:save(cfg,spec)
            with ExitStack() as stack:
                if tag=="sentinel":counts=instrument(stack)
                if (path/"result.json").exists():
                    r=read(path/"result.json")
                else:r=solve(request,path,o,120000,worker)
                assert r["engine"]=="macro" and not r["fallback"]
                assert r["objective"]==score and r["status"]==("UNSAT" if score is None else "OPTIMAL" if score else "SAT"),(tag,r.get("objective"),r.get("diagnostic"),score)
                seq=inspect_case(tag,r)
                start=time.monotonic_ns()
                proof=verify(request,path,tag!="sentinel",config=o,timeout_ms=120000)
                if tag=="sentinel" and not (root/"probe.json").exists():
                    assert counts["release.encoding"]<100 and counts["audit5.model"]<100
                    save(root/"probe.json",counts)
                dest=root/"audit"/(tag+".json")
                if not dest.exists():save(dest,dict(ns=time.monotonic_ns()-start,check=proof))
                else:assert proof==read(dest)["check"]
                print(tag,r["objective"],r["actualCalls"],seq,proof["proofLevel"],flush=True)
    finally:worker.close()


if __name__=="__main__":main(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3:])
