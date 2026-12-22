"""Bit-parallel exhaustive interpretation of actual Macro circuits, no SAT calls."""
from pathlib import Path
from functools import lru_cache
import sys,json
from release import encoding,frontend,domain,active_bounds
from audit5 import active,model,source
from truth import graph_sets


@lru_cache(None)
def rows(n):
    # One bit position per complete valuation, including inactive assignments.
    assert n<=19
    ones=(1<<(1<<n))-1
    return ones,[ones//((1<<(1<<i))+1) for i in range(n)]


def truth(pr):
    c=pr.c
    ones,xs=rows(len(c.inputs))
    inputs=iter(xs)
    table=[0,ones]
    def val(x):return table[x] if x>0 else ones^table[-x]
    for op,args in c.defs[2:]:
        if op=="var": z=next(inputs)
        elif op=="and":
            z=ones
            for arg in args:z&=val(arg)
        elif op=="iff":z=ones^val(args[0])^val(args[1])
        else:raise ValueError(op)
        table.append(z)
    feasible=ones
    for _,x in c.facts:feasible&=val(x)
    return feasible,val


def key(g):
    return json.dumps(g,sort_keys=True)


def main(kit):
    cells=steps=queries=assignments=decoded=0
    for name,path,src,db,_,_ in graph_sets(kit):
        p=frontend.load(path)[2]
        model.same(p,src,"source")
        a=domain.allocate(p)
        bd=domain.bound(p,a)
        f=active_bounds.derive(p,a,bd)
        model.same(f,active.derive(src,a,bd),"global facts")
        pool=source.truth(src,src["B"])[0]
        old={}
        for cell in db["prefixM"]:
            m=cell["m"]
            w=p["n"]+m
            initial=encoding.construct(p,a,w)
            ones,variables=rows(len(initial.c.inputs))
            feasible,values=truth(initial)
            assignments+=ones.bit_length()
            # Recover every satisfying graph identity and check the reverse inclusion.
            actual={}
            left=feasible
            while left:
                mask=left&-left
                left-=mask
                graph,scores=encoding.recover(initial,a,lambda i:bool(values(i)&mask))
                ref=source.verify_graph(src,src["B"],graph)
                assert all(ref["samples"]) and ref["structural"]
                assert all(ref[k]==v for k,v in scores.items() if k!="gains")
                assert tuple(scores["gains"])==source.gains(ref["objective"],ref["directions"])
                assert key(graph) not in actual
                actual[key(graph)]=mask
                decoded+=1
            assert actual.keys()=={key(r[-1]) for r in pool if len(r[-1]["nodes"])<=w}

            def evaluate(kind,after=None,base=None,locks=(),threshold=None):
                nonlocal queries
                q=dict(kind=kind,m=m,after=after,incumbent=base,step=1 if after is None else 2,
                       locks=list(locks),threshold=threshold)
                pr=encoding.construct(p,a,w)
                lits=pr.query_literals(q)
                other=encoding.construct(src,a,w)
                assert active.predicate(other,q)==lits
                assert pr.c.descriptor()==other.c.descriptor()
                bits,val=truth(pr)
                for lit in lits: bits&=val(lit)
                expected=0
                for k,g,o,graph in pool:
                    size=len(graph["nodes"])-p["n"]
                    ok=size<=m and (after is None or size>after) and (base is None or g>tuple(base))
                    ok=ok and g[:len(locks)]==tuple(locks) and (threshold is None or g[len(locks)]>=threshold)
                    assert active.accepts((k,g,o,graph),q)==ok
                    if ok: expected|=actual[key(graph)]
                assert bits==expected,(name,q)
                queries+=1

            evaluate("FEASIBLE")
            cells+=1
            old[m]=gain=cell["gains"]
            for prior in range(m):
                prev=old[prior]
                evaluate("EXTEND" if prev is None else "DELTA",prior,prev)
                steps+=1
            for i,level in enumerate(initial.levels):
                locks={g[:i] for k,g,o,graph in pool if len(graph["nodes"])<=w}
                locks.add((0,)*i)
                for prefix in locks:
                    for x in range(level["lo"]-1,level["hi"]+2):
                        evaluate("LEVEL",locks=prefix,threshold=x)
            ext=active_bounds.outside(f,m,gain)
            model.same(ext,active.exterior(f,m,gain),"outside")
            for k,g,o,graph in pool:
                M=len(graph["nodes"])-p["n"]
                edges={(i,j) for i,(_,args) in enumerate(graph["nodes"]) for j in args}
                assert not f["impossible"] and M>=f["M"] and len(edges)-M>=f["D"] and len(edges)>=active_bounds.floor(f)
                if M>m:
                    assert ext["reason"]!="EMPTY" and len(edges)>=ext["edge"]
                    assert all(b is None or b>=v for b,v in zip(ext["upper"],g,strict=True))
                    assert ext["reason"]=="OPEN" or list(g)<=gain
        print(name,len(pool),len(old),queries)
    assert (cells,steps)==(45,44)
    print("prefixes, transitions, predicates, base assignments, decoded",cells,steps,queries,assignments,decoded)


if __name__=="__main__": main(Path(sys.argv[1]))
