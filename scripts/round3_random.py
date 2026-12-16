"""Seeded finite reference. No project grammar, quotient, planner or enumerator."""
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations, product, permutations
from pathlib import Path
import json, random, sys, subprocess
from round3_graphs import save, native, witness_truth, ROOT

SEED=19873123


def graphs(B,ops):
    def grow(g):
        n=len(g)
        if {i for row in g for i in row[1:]}==set(range(n-1)):
            yield g
        if n<B:
            for op,d in ops:
                for args in product(range(n),repeat=d):
                    yield from grow(g+[[op,*args]])
    for m in range(1,3):
        for ap in combinations(["x0","x1"],m):
            yield from grow([[a] for a in ap])


def normalized(g):
    # Minimize over all vertex numberings. Operator twins remain distinct.
    return min(tuple((g[i][0],tuple(p.index(j) for j in g[i][1:])) for i in p)
               for p in permutations(range(len(g))))


def check_case(pair):
    folder,ast=pair
    B=ast["B"]
    u,b=ast["unary"],ast["binary"]
    cmp=ast["cmp"]
    raw=ast["source"]
    pos="1,0;1,1;0,1::1"
    neg="0,0;0,0;0,0::1"
    alpha=u+","+("U" if b=="Until" else "&")
    req=folder/"problem.json"
    (folder/"task.trace").write_text(f"{pos}\n---\n{neg}\n---\n{alpha}\n---\n[{B-2}]\n---\n\n---\n{raw}")
    save(req,dict(schema=1,B=B,trace="task.trace",objectives=[dict(kind="max-count",op=b),dict(kind="min-size")]))
    save(folder/"generation.json",ast)
    rows=[]
    table={}
    for g in graphs(B,[(u,1),(b,2)]):
        ops=[v[0] for v in g]
        k=ops.count(b)
        count=ops.count(u)
        trigger=ast["domain"]
        active=trigger in ops or trigger=="DAGNode - Literal" and len(g)>1
        threshold=ast["n"]
        test= {"<":count<threshold,"=":count==threshold,">=":count>=threshold}[cmp]
        root=g[-1][0]==ast["root"]
        structural=(not active or (root and test)) if ast["inside"] else (not active or test) and root
        sample=witness_truth(g,pos) and not witness_truth(g,neg)
        row=dict(graph=g,bindings={},active=active,structuralOK=structural,sampleOK=sample,objective=[k,len(g)])
        rows.append(row)
        if structural and sample:
            table[normalized(g)]=row["objective"]
    assert {r["active"] for r in rows}=={True,False}
    with (folder/"graphs.jsonl").open("w") as stream:
        for row in rows:
            print(json.dumps(row),file=stream)
    prefix=[max((v for v in table.values() if v[0]<=i),key=lambda v:(v[0],-v[1]),default=None) for i in range(B)]
    save(folder/"prefix.json",prefix)
    def validate(path,r,i):
        assert r["objective"]==prefix[i] and r["status"]==("OPTIMAL" if prefix[i] else "UNSAT"),(path,i,prefix,r)
        if prefix[i]:
            assert not r["bindings"]
            g=[[d["op"],*d["args"]] for d in r["dag"]]
            assert table[normalized(g)]==prefix[i],(path,g)
    for name,engine,options,i in [("fixed-"+str(j),"macro",["--search","fixed","--b",str(j)],j)
                                    for j in range(B)]+[("guided","macro",["--search","guided","--reuse","both"],B-1),
                                                        ("tiny","tiny",["--search","full"],B-1)]:
        path=folder/name
        cmd=[sys.executable,"-B",str(ROOT/"scripts/solve_extensions.py"),"--request",str(req),"--output",
             str(path),"--engine",engine,*options]
        with path.with_suffix(".log").open("w") as f:
            print(json.dumps(cmd),file=f,flush=True)
            rc=subprocess.call(cmd,stdout=f,stderr=subprocess.STDOUT,timeout=120)
            print("exit",rc,file=f)
        assert rc==0,path
        r=json.loads((path/"result.json").read_bytes())
        validate(path,r,i)
        if name=="guided":
            plan=r["binaryPlan"]
            assert all(not plan["infeasible"] and plan["kMin"]<=k<=plan["kMax"] for k,n in table.values())
            for entry in r["rounds"]:
                validate(path,json.loads((path/entry["evidence"]).read_bytes()),entry["b"])
    return dict(case=folder.name,graphs=len(rows),prefix=prefix,feasible=len(table))


def guarded(pair):
    folder,ast=pair
    folder.mkdir()
    try:
        return check_case(pair)
    except (AssertionError,KeyError) as exc:
        save(folder/"failure.json",dict(original=ast,diagnostic=str(exc)))
        best=ast
        for smaller in range(ast["B"]-1,1,-1):
            test=folder/f"shrink-{smaller}"
            test.mkdir()
            try:
                check_case((test,dict(ast,B=smaller)))
            except (AssertionError,KeyError):
                best=dict(ast,B=smaller)
        save(folder/"minimal-bound.json",best)
        raise


def main(out):
    out.mkdir()
    rng=random.Random(SEED)
    tasks=[]
    for i in range(12):
        u,b=rng.choice(["X","F"]),["And","Until"][i%2]
        domain=[u,b,"DAGNode - Literal"][i%3]
        root=rng.choice([b,u])
        n,cmp=rng.randrange(1,3),rng.choice(["=","<",">="])
        inside=i%4!=2
        fact=f"all letter: {domain} | #({u} & childrenAndSelfOf[root]) {cmp} {n}"
        end=f"root in {root}"
        fact=fact+" && "+end if inside else f"({fact}) and {end}"
        ast=dict(seed=SEED,index=i,B=3+i%2,domain=domain,inside=inside,unary=u,binary=b,
                 n=n,cmp=cmp,root=root,source="fact { "+fact+" }")
        tasks.append((out/str(i),ast))
    with ThreadPoolExecutor(2) as pool:
        rows=list(pool.map(guarded,tasks))
    save(out/"results.json",rows)
    print(json.dumps(dict(seed=SEED,graphs=sum(r["graphs"] for r in rows),
        prefixes=sum(len(r["prefix"]) for r in rows),feasible=sum(r["feasible"] for r in rows))))


if __name__=="__main__":
    main(Path(sys.argv[1]).resolve())
