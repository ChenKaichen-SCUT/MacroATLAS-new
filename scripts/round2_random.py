"""Independent streaming DAG enumeration and seeded constraint mutations, B <= 5."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations, product
import json
import os
from pathlib import Path
import random
import subprocess
import sys

from check_extensions import example, put
from round2_audit import Spec, OP, FULL, BINARY, verify, key, derive, check, metrics, need, load, ROOT

SEEDS=(715393,130783,991819)


def invoke(req,out,engine,mode,*args):
    cmd=[sys.executable,"-B",str(ROOT/"scripts/solve_extensions.py"),"--request",str(req),
         "--engine",engine,"--search",mode,"--output",str(out),"--timeout-ms","120000",*args]
    with out.with_suffix(".log").open("w") as log:
        print(json.dumps(cmd),file=log,flush=True)
        proc=subprocess.run(cmd,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,timeout=150)
        print("exit",proc.returncode,file=log)
    need(proc.returncode==0,cmd)
    r=load(out/"result.json")
    metrics(out,r)
    return r


def graphs(p):
    """AP prefix and child-before-parent numbering. Allow every ordered pair, including diagonals."""
    ops=[(FULL[t],1+int(t in BINARY)) for t in p.task.operators]
    def visit(dag):
        if {j for _,args in dag for j in args}==set(range(len(dag)-1)):
            yield dag
        if len(dag)<p.B:
            for op,arity in ops:
                for args in product(range(len(dag)),repeat=arity):
                    yield from visit(dag+[(op,args)])
    for n in range(1,len(p.aps)+1):
        for subset in combinations(sorted(p.aps),n):
            yield from visit([(ap,()) for ap in subset])


def candidates(p):
    for graph in graphs(p):
        labels=Counter(op for op,_ in graph)
        rows=[dict(op=o,args=list(args)) for o,args in graph]
        choices=[[i for i,(op,_) in enumerate(graph) if op==label]+([None] if s in p.optional else [])
                 for s,label in p.names.items()]
        for selection in product(*choices):
            active={s:i for s,i in zip(p.names,selection) if i is not None}
            if len(set(active.values()))!=len(active):
                continue
            index={**active,**{o:i for i,(o,_) in enumerate(graph) if o in p.aps}}
            def hit(item):
                if not set((item[0],item[-1]))<=index.keys():
                    return False
                args=graph[index[item[0]]][1]
                target=index[item[-1]]
                return target in args if len(item)==2 else target==args[int(item[1]=="R")]
            vec=[len(graph) if g.kind=="min-size" else labels[g.op] if g.op else sum(map(hit,g.items))
                 for g in p.goals]
            w=dict(objective=vec,bindings=active,dag=rows)
            if verify(p,p.hi,w):
                yield w,labels


def enumerate_all(p,out):
    plan=derive(p)
    best=[None]*(p.hi+1)
    count=0
    with out.open("w") as log:
        for w,labels in candidates(p):
            count+=1
            k=sum(n for op,n in labels.items() if OP.get(op) in BINARY)
            v=w["objective"]
            need(not plan["infeasible"] and plan["kMin"]<=k<=plan["kMax"],w,plan)
            need(set(plan["requiredAP"])<=labels.keys(),w)
            for op in plan["lower"]:
                need(plan["lower"][op]<=labels[op]<=plan["upper"][op],w,op)
            for b in range(k):
                need(v[-1]>=b+1+plan["leafMin"]+plan["unaryMin"],w,b)
            for b in range(k,p.hi+1):
                if best[b] is None or key(p,v)<key(p,best[b]):
                    best[b]=v
            print(json.dumps(dict(w,k=k)),file=log)
    return best,count


def generate(folder,seed):
    rng=random.Random(seed)
    for index in range(10):
        B=1+index%5
        binary=rng.choice(["And","Or","Until"])
        unary=rng.choice(["F","G","X"])
        name=binary+str(rng.randint(0,999))
        neg=index in (0,2,7)
        aps=2 if index in (3,8) else 1
        guard=f"all t{index}: Neg | t{index}.l in Literal and root in {unary}"
        facts=[]
        optional={}
        goals=[]
        graph=[(f"x{i}",) for i in range(aps)]
        if index in (0,5):
            facts=[guard] if neg else ["root = x0"]
        elif index in (1,6):
            graph.append((unary,0))
            facts=[f"root in {unary}"]
        elif neg:
            graph.extend([("Neg",0),(unary,1)])
            facts=[guard,"#(Neg & childrenAndSelfOf[root]) = 1"]
        else:
            if index in (4,9):
                graph.extend([(unary,0),(binary,1,1)])
                facts=[f"root = {name}",f"{name}.l = {unary}0",f"{name}.r = {unary}0",f"{unary}0.l = x0"]
            else:
                graph.append((binary,0,1))
                facts=[f"root = {name}",f"{name}.l = x0","x1 in childrenOf["+name+"]"]
            optional={binary+"1000":binary}
            goals=[dict(kind="retain-ports",items=[[name,"L","x0"],[name,"R",f"x{aps-1}"],
                                                  [binary+"1000","L","x0"]])]
        lo=sum(n[0]==unary for n in graph)
        decl=f"one sig {name} extends {binary} {{}}\n" if goals else ""
        if index in (4,9):
            decl+=f"one sig {unary}0 extends {unary} {{}}\n"
        levels=[dict(kind="max-count",op=binary),dict(kind="min-count",op=unary)]
        if index>=5:
            levels.reverse()
        goals+=levels+[dict(kind="min-size")]
        positive,negative=",".join(["1"]*aps),",".join(["0"]*aps)
        if index in (2,7):
            positive,negative=negative,positive
        tail=rng.randint(1,2)
        def lasso(bits):
            return ";".join([bits]*tail)+"::"+str(tail-1)
        # A single local edit can be redundant, feasible with a new witness, or contradictory.
        base=f"#({unary} & childrenAndSelfOf[root]) >= {lo}"
        mutation=[f"#({unary} & childrenAndSelfOf[root]) > {B}",f"#({unary} & childrenAndSelfOf[root]) > {lo}",
                  f"#({unary} & childrenAndSelfOf[root]) <= {lo}",f"#({unary} & childrenAndSelfOf[root]) < {lo}"][index%4]
        for j,condition in enumerate((base,mutation)):
            text=decl+"\n".join("fact { "+c+" }" for c in facts+[condition])
            name_tag=f"{index:02d}-{j}"
            req=example(folder/name_tag,B,aps,lasso(positive),lasso(negative),
                        ",".join([OP[binary],OP[unary]]+(["!"] if neg else [])),text,optional=optional,objectives=goals)
            put(req.parent/"construction.json",dict(seed=seed,index=index,mutation=bool(j),baseGraph=graph,
                expression=condition,source=base))
            yield req


def run(req):
    d=req.parent
    p=Spec(req)
    best,count=enumerate_all(p,d/"feasible.jsonl")
    if not load(d/"construction.json")["mutation"]:
        need(count>0,"invalid base construction",d)
    put(d/"prefix.json",best)
    full=invoke(req,d/"tiny","tiny","full")
    need(full["objective"]==best[-1] and full["status"]==("UNSAT" if best[-1] is None else "OPTIMAL"),d)
    if best[-1]:
        need(verify(p,p.hi,full),d,"tiny")
    r=invoke(req,d/"guided","macro","guided")
    check(p,d/"guided")
    need(r["objective"]==best[-1],d,r["objective"],best)
    for row in r["rounds"]:
        need(row["objective"]==best[row["b"]],d,row,best)
    return dict(case=str(d.relative_to(d.parents[1])),B=p.B,feasible=count,prefix=best,
                rounds=len(r["rounds"]),status=r["status"],certificate=r["certificate"])


def main(out):
    out.mkdir()
    reqs=[req for seed in SEEDS for req in generate(out/str(seed),seed)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(run,reqs))
    put(out/"results.json",rows)
    print(json.dumps(dict(seeds=SEEDS,problems=len(rows),status=Counter(x["status"] for x in rows),
                          feasible=sum(x["feasible"] for x in rows),prefixes=sum(len(x["prefix"]) for x in rows),
                          executed=sum(x["rounds"] for x in rows))))
    need(len(rows)==60 and {r["B"] for r in rows}==set(range(1,6)),rows)


if __name__=="__main__":
    main(Path(sys.argv[1]).resolve())
