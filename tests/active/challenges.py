"""Instantiate fresh constrained checks from a frozen revision. Source oracle first."""
import json,sys,hashlib
from pathlib import Path
from audit5 import source


def save(path,obj):
    path.write_text(json.dumps(obj,indent=2,sort_keys=True)+"\n")


def initial_inputs(seed):
    key=hashlib.sha256((seed+"/unseen").encode()).hexdigest()
    k=3+int(key[:4],16)
    a,b="Anchor"+key[5:11],"Other"+key[12:18]
    yield "conditional",2,"F,G",f"fact {{ root=x0 some F (some F implies (all v:F | maxsome[{k}] F)) }}",{},[4,2]
    yield "alias",2,"U",f"""one sig {a} extends Until {{}}
one sig {b} extends {a} {{}}
fact {{ root={b} {a}.l=x0 {b}.r=x0
maxsome[{k+1}] (subDAG[root] & ({a}->x0 + {b}->x0)) }}""",dict(objectives=[
        dict(kind="retain-ports",items=[[a,"L","x0"],[b,"L","x0"],[b,"R","x0"]]),
        dict(kind="retain-pairs",items=[[b,"x0"],[a,"x0"]])]),[2,1,1,1]
    yield "empty-lock",2,"F,G",f"""fact {{ root=x0 no G (all z:G | maxsome[{k+2}] F) }}
soft[1] fact {{ #F=2 }}
soft[0] fact {{ #F=1 }}""",{},[0,1,-2]
    yield "inherit",3,"F,G",f"fact {{ root in G }} soft[{k+3}] fact {{ root.l=x0 }}",{},[1,1]


def second_inputs(seed):
    key=hashlib.sha256((seed+"/second-review").encode()).hexdigest()
    k=3+int(key[:4],16)
    a,b="Base"+key[6:12],"Sub"+key[12:18]
    yield "conditional",2,"F,G",f"""fact {{ root=x0 some F
(some G implies (all z:F | maxsome[{k}] (G+F))) }}""",{},[2,2]
    yield "alias",2,"G,U",f"""one sig {a} extends G {{}}
one sig {b} extends {a} {{}}
fact {{ root in Until root.l={a} root.r={b} {a}.l=x0 }}""",dict(objectives=[
        dict(kind="retain-pairs",items=[[b,"x0"],[a,"x0"]]),
        dict(kind="min-size"),
        dict(kind="retain-ports",items=[[a,"C","x0"],[b,"C","x0"]])]),[1,3,1,2]
    yield "empty-lock",2,"F,G,X",f"""fact {{ root=x0 no X (all z:X | maxsome[{k+1}] G) }}
soft[1] fact {{ #(F+G)=2 }}
soft[0] fact {{ some G }}""",{},[0,1,-1]
    yield "inherit",3,"F,U",f"""fact {{ root.l=x0 root.r=x0 }}
soft[{k+2}] fact {{ root in Until }}""",{},[1,1]


def inputs(seed):
    key=hashlib.sha256((seed+"/third-review").encode()).hexdigest()
    k=3+int(key[:4],16)
    a,b,c="First"+key[5:9],"Alias"+key[10:15],"Leaf"+key[16:23]
    yield "conditional",3,"F,G",f"""fact {{ root=x0 some F
(some G implies (all z:G | maxsome[{k}] F)) }}""",{},[2,3]
    yield "alias",2,"F,U",f"""one sig {a} extends Until {{}}
one sig {b} extends {a} {{}}
one sig {c} extends F {{}}
fact {{ root={b} {a}.l={c} {b}.r={c} {c}.l=x0 }}""",dict(objectives=[
        dict(kind="retain-ports",items=[[a,"L",c],[b,"R",c],[c,"C","x0"]]),
        dict(kind="min-count",op="F"),
        dict(kind="retain-pairs",items=[[a,c],[b,c]]),dict(kind="min-size")]),[3,1,1,3,2]
    yield "empty-lock",2,"F,G,X",f"""fact {{ root in X no G (all z:G | maxsome[{k+1}] X) }}
soft[1] fact {{ root.l in F }}
soft[0] fact {{ root.l=x0 }}""",{},[0,1,-2]
    yield "inherit",3,"F,G,U",f"""fact {{ root in Until root.l=x0 root.r=x0 }}
soft[{k+2}] fact {{ root.l=root.r }}""",{},[1,1]


def main(seed,folder,group):
    generator={"--initial":initial_inputs,"--second":second_inputs,"--final":inputs}[group]
    folder.mkdir()
    jobs=[]
    for name,q,ops,expr,meta,hand in generator(seed):
        f=folder/(name+".json")
        trace=f.with_suffix(".trace")
        trace.write_text(f"1::0\n---\n0::0\n---\n{ops}\n---\n[{q}]\n---\n\n---\n{expr}\n")
        save(f,dict(schema=1,trace=trace.name,B=1+q,**meta))
        p=source.read(f)
        pool,hist=source.truth(p,1+q)
        expected=source.optimum(pool,q)
        assert expected==hand,(name,expected,hand)
        jobs.append((name,f,expected))
        save(folder/(name+".truth.json"),dict(seed=seed,hist=hist,hand=hand,oracle=expected))
        print("independent",name,expected,hist,flush=True)
    from batch import options
    from release.search import solve,Alloy
    from audit5.certificate import verify
    worker=Alloy(folder/"worker.log")
    try:
        for name,f,expected in jobs:
            out=folder/name
            o=options(stopRule="classic" if name=="inherit" else "enhanced")
            save(folder/(name+".options.json"),o)
            r=solve(f,out,o,120000,worker)
            assert r["objective"]==expected and r["status"]=="OPTIMAL",r.get("diagnostic")
            proof=verify(f,out,True,config=o,timeout_ms=120000)
            assert proof["proofLevel"]=="source-enumerated"
            if name=="inherit":
                methods=[row["method"] for row in r["scopes"][-1]["rounds"]]
                assert methods==["FRESH"]+(["EXTEND"] if group=="--second" else [])+["INHERIT","INHERIT"]
                assert proof["deltas"]==["INHERIT","INHERIT"]
            if name in ("conditional","empty-lock"):
                count=2 if name=="conditional" and group=="--final" else 1
                assert proof["deltas"]==["IMPROVE"]*count
            if name=="empty-lock":
                a,b=r["scopes"][-1]["rounds"]
                assert a["locked"]==[0,0,0] and b["locked"]==[0,1,-1 if group=="--second" else -2]
            save(folder/(name+".audit.json"),proof)
            print("verified",name,r["gains"],r["actualCalls"],proof["deltas"],flush=True)
    finally:worker.close()


if __name__=="__main__":main(sys.argv[1],Path(sys.argv[2]),sys.argv[3] if len(sys.argv)>3 else "--final")
