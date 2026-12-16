"""Rebuild negative certificates from accepted runs, repairing redundant copies and file hashes."""
from pathlib import Path
import json
import shutil
import sys
from verify_source_certificate import read, lines, need, sha, verify, Reject


def put(p,x):
    p.write_bytes((json.dumps(x,ensure_ascii=False,indent=2)+"\n").encode())


def run(out,study,r4,legacy):
    out.mkdir()
    summary={}
    def case(name):
        if name in ("P1","P6","T19","T20"):
            return legacy/("P" if name.startswith("P") else "TZ")/(name+"-macro-guided-on")
        if name[0].isupper():
            return r4/(name if "-" in name else name+"-macro-guided-on")
        return study/(name+"-macro")
    def attempt(name,label,reason,attack):
        base=case(name)
        dest=out/label
        shutil.copytree(base,dest)
        original=(dest/"input.trace").read_bytes()
        def check():
            return verify(base/"request.json",dest,True,original)
        positive=check()
        a,p,r=[read(dest/f) for f in ("analysis.json","source-proof.json","result.json")]
        bound=dest/"bound-proof.json"
        f=read(bound) if bound.exists() else {}
        rounds=[(dest/("round-"+str(v["b"]))) for v in r["rounds"]]
        def model(old,new):
            changed=False
            for rd in rounds:
                for q in rd.glob("*.als"):
                    text=q.read_text()
                    if old in text:
                        q.write_bytes(text.replace(old,new).encode())
                        changed=True
            need(changed,"absent model target",old)
        def registry(fn):
            q=rounds[0]/"machine.json"
            registry=read(q)
            fn(registry)
            put(q,registry)
        def query(i,j,fn):
            rd=rounds[i]
            qs=lines(rd/"queries.jsonl")
            events=lines(rd/"events.jsonl")
            q=qs[j]
            fn(q)
            for event in events[2*j:2*j+2]:
                for key in event.keys() & q.keys():
                    event[key]=q[key]
            for file,rows in (("queries.jsonl",qs),("events.jsonl",events)):
                (rd/file).write_bytes("".join(json.dumps(row)+"\n" for row in rows).encode())
        def change(i,**updates):
            path=rounds[i]/"result.json"
            row=read(path)
            row.update(updates)
            put(path,row)
            for k,v in updates.items():
                if k in r["rounds"][i]:
                    r["rounds"][i][k]=v
                if rounds[i]==rounds[-1] and k in r:
                    r[k]=v
        def lift():
            c=next(z["clause"] for z in a["clauses"] if z["clause"]["trigger"]!="ALWAYS")
            c.update(trigger="ALWAYS",unconditional=True,activationLabel=None,reason="outside a binder")
            a["guards"]=[g for g in a["guards"] if g["then"]["offset"]!=c["offset"]]
        def swap():
            x,y=a["clauses"][:2]
            x["clause"]["binderId"],y["clause"]["binderId"]=y["clause"]["binderId"],x["clause"]["binderId"]
        def exchange():
            for entry in a["clauses"]:
                c=entry["clause"]
                if c["port"] in ("L","R"):
                    c["port"]="L" if c["port"]=="R" else "R"
                    return
            raise ValueError("no endpoint")
        def cycles(n):
            # Corrupt the cited parent, retaining the original node ids and layers.
            steps=a["derivations"]
            x=next(z for z in steps if z["id"]=="A:F")
            if n==1:
                x["parents"]=["A:F"]
            else:
                x["parents"]=["C:34"]
                x.update(rule="EXIST",origin=34)
                if n==2:
                    next(z for z in steps if z["id"]=="C:34")["parents"]=["A:F"]
        def guards():
            for c in a["clauses"]:
                c["clause"].update(trigger="NON_LITERAL",domain="NonLiteral")
            a["guards"]=[dict(when="NonLiteral",then=c["clause"],by="operator") for c in a["clauses"]]
        def nonoptimal():
            # G(x0) genuinely satisfies this instance. The missing improvement
            # can only be detected by optimality or threshold reasoning.
            change(0,objective=[2],dag=[dict(op="x0",args=[]),dict(op="G",args=[0])],counts={"x0":1,"G":1})
            f["objective"]=[2]
        def static():
            for rd in rounds:
                shutil.rmtree(rd)
            r.update(rounds=[],certificate="STATIC_UNSAT",solverCalls=0,totalSolverCalls=0,
                     status="UNSAT",objective=None,dag=None)
            f.update(rounds=[],certificate="STATIC_UNSAT",objective=None,lastB=None)
        def truncate():
            rd=rounds[1]
            rd.rename(dest/"interrupted")
            r["rounds"].pop(1)
            f["rounds"].pop(1)
        def swap_sample():
            # Reuse the successful prefix on a different sample with identical
            # constraints and alphabet. Bind the new byte identity as well.
            nonlocal original
            original=original.replace(b"0;1::1",b"0;0::1")
            (dest/"input.trace").write_bytes(original)
            r["traceSha256"]=p["identity"]["trace"]=sha(original)
        def replace_g():
            src=read(case("OK1")/"source-proof.json")
            foreign=next(x for x in src["derivations"] if x["fact"]=="T::G")
            a["derivations"].append(foreign)
        attack(locals())
        if bound.exists():
            a["binaryPlan"]=f["binaryPlan"]=r["binaryPlan"]
            put(bound,f)
        p.update(consumers=a,derivations=a["derivations"],rounds=r["rounds"])
        p["outcome"]={k:r.get(k) for k in p["outcome"]}
        p["files"]={q.relative_to(dest).as_posix():sha(q.read_bytes()) for q in dest.glob("round-*/*")
                    if q.suffix in (".als",".smt2",".json",".jsonl",".txt")}
        put(dest/"analysis.json",a)
        put(dest/"result.json",r)
        put(dest/"source-proof.json",p)
        try:
            check()
        except Reject as err:
            summary[label]=dict(source=str(base.name),before=positive,expected=reason,diagnostic=str(err))
            put(out/"attacks.json",summary)
            need(str(err).startswith(reason),"wrong rejection",label,str(err))
            return
        raise RuntimeError("accepted "+label)

    for name in ("P1","P6","T19","T20","GB1","GB2","GB3","RH1","RH2","MIX"):
        attempt(name,"hoist-"+name,"JVM execution IR",lambda d:d["lift"]())
    def test(case,label,reason,fn):
        attempt(case,label,reason,fn)
    test("alpha2","cross-block","source binding tree",lambda d:d["p"]["occurrences"][-1].__setitem__(3,2))
    test("alpha3","same-name","consumer binding",lambda d:d["swap"]())
    test("alpha2","domain","binder",lambda d:d["a"]["syntax"][0]["parts"][0].update(domain="ResponseHoles"))
    test("GB2","lost-consequent","source obligation",lambda d:d["p"]["obligations"].pop())
    test("chain","invented-hard","JVM execution IR",lambda d:d["a"]["clauses"].append(d["a"]["clauses"][0]))
    test("alpha2","unicode-coordinate","byte coordinates",lambda d:d["p"]["spans"][0].__setitem__(0,0))
    for n in (1,2,3):
        test("chain","cycle-"+str(n),"illegal proof" if n==1 else "cyclic",lambda d:d["cycles"](n))
    test("chain","lost-premise","illegal proof",lambda d:d["a"]["derivations"][-1].update(parents=[]))
    test("chain","assumed","illegal proof",lambda d:d["a"]["derivations"][-1].update(rule="BASE",parents=[]))
    test("GB2","foreign-root","illegal proof",lambda d:d["replace_g"]())
    test("chain","local-to-global","fact scope",lambda d:d["a"]["derivations"][-1].update(scope="b=0"))
    test("alpha0","nonliteral","JVM execution IR",lambda d:d["guards"]())
    test("protected","ports","JVM execution IR",lambda d:d["exchange"]())
    test("RH2-atlas-b-full-off","ignore-LRL","explicit subtree",lambda d:d["model"](" + childrenAndSelfOf[root.l.r.l]",""))
    test("RH2-atlas-b-full-off","existential","subset model",lambda d:d["model"]("root.l in Imply","some root.l & Imply"))
    test("alpha0","invent-prop","Moore output",lambda d:d["registry"](lambda m:m["colors"][1].append("p")))
    test("private","private-length","private lengths",lambda d:d["model"]("#e.cost = 1","#e.cost = 0"))
    test("alpha0","activation","Moore output",lambda d:d["registry"](lambda m:m["colors"][2].remove("d")))
    test("alpha0","first-layer","global coordinate",lambda d:d["change"](0,globalFibers=6))
    test("alpha0","second-layer","sample coordinate",lambda d:d["registry"](lambda m:m["catalog"].pop()))
    test("alpha0","virtual-root","guard applications",lambda d:d["model"]("fact { (R.fiber.qo","fact { (R.target.state"))
    test("protected","shared-twice","object counts",lambda d:d["change"](0,counts={"Until":1,"F":2,"x0":1}))
    test("protected","saturation","fiber observation",lambda d:d["a"]["caps"].update(F=1))
    test("chain","label","tag set",lambda d:d["model"]("ofF: set Unit","ofExtra: set Unit"))
    for field in ("lower","upper","kMin","kMax"):
        def alter(d):
            plan=d["r"]["binaryPlan"]
            if field in ("lower","upper"):
                plan[field]["F"]+=1 if field=="lower" else -1
            else:
                plan[field]+=1 if field=="kMin" else -1
        test("chain","bound-"+field,"arithmetic "+field,alter)
    test("M04","direction","priorities",lambda d:d["f"]["directions"].reverse())
    test("M04","skip-threshold","threshold",lambda d:(d["query"](0,1,lambda q:q["probe"].update(value=1)),d["model"]("score0 >= 2","score0 >= 1")))
    test("M04","released-lock","lock",lambda d:(d["query"](0,3,lambda q:q.update(locks=[])),d["model"]("fact { score0 = 0 }\n","")))
    test("M04","residual","stop residual",lambda d:d["f"].update(residual=100))
    test("M04","delta-sat-inherit","exhaustive prefix",lambda d:d["change"](1,**{
        k:v for k,v in read(d["rounds"][0]/"result.json").items() if k in
        ("objective","dag","counts","binaryUsed","levels","originB")}))
    test("M04","false-negative","source decision",lambda d:d["query"](1,0,lambda q:q.update(
        backendStatus="UNSAT",status="UNSAT",witness=None,objective=None)))
    test("M04","cross-sample","rejected source witness",lambda d:d["swap_sample"]())
    test("GB2","legal-suboptimal","exhaustive prefix",lambda d:d["nonoptimal"]())
    test("R02-macro-fixed-on-0","fixed-global","result domain",lambda d:d["r"].update(domain="FULL_B"))
    test("GB2","false-static","static contradiction",lambda d:d["static"]())
    test("M04","model","actual model threshold",lambda d:d["model"]("score0 >= 2","score0 >= 0"))
    test("M04","missing-round","prefix",lambda d:d["truncate"]())
    test("inherit","unknown-inherit","unknown decision",lambda d:d["query"](1,0,lambda q:q.update(
        backendStatus="UNKNOWN",status="UNKNOWN")))
    test("M04","ownership","inheritance proof",lambda d:d["change"](2,levels=[]))
    test("GB2","trace-bytes","input bytes",lambda d:(d["dest"]/"input.trace").write_bytes(b"\n"+d["original"]))
    test("M04","solver-switch","invocation",lambda d:put(d["dest"]/"command.json",[
        ("full" if s=="guided" else s) for s in read(d["dest"]/"command.json")]))
    print("rejected",len(summary))


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
