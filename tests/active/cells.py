"""Bit-parallel exhaustive interpretation of actual Macro circuits, no SAT calls."""
from pathlib import Path
from functools import lru_cache
import sys,json
from release import encoding,frontend,search,domain,blocks,active_bounds
from audit5 import active,model,source
from truth import cases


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
    if not feasible:return None
    gains=[]
    for level in pr.levels:
        counts=[feasible]
        for x in level["bits"]:
            yes=val(x)
            nxt=[0]*(len(counts)+1)
            for j,bits in enumerate(counts):
                nxt[j]|=bits&~yes
                nxt[j+1]|=bits&yes
            counts=nxt
        best=max(j for j,bits in enumerate(counts) if bits)
        feasible=counts[best]
        gains.append(best-level["shift"])
    return gains


def main(kit):
    cells=steps=0
    for name,request,src,mode,implicit,db,pool in cases(kit):
        o=search.config(search="guided",materialization="progressive",semantics=mode,findAny=not implicit)
        p=frontend.load(request)[2]
        model.same(p,src,"source")
        a=domain.allocate(p,p["B"])
        bd=domain.bound(p,a,mode,implicit)
        f=active_bounds.derive(p,a,bd,o)
        model.same(active.derive(src,a,bd,o),f,"global upper")
        plan=blocks.analyze(p,a,o)
        book=blocks.catalog(p,plan)
        old={}
        def evaluate(m,b,after=None):
            base=old[tuple(after)] if after else None
            q=dict(kind="FEASIBLE" if not after else "EXTEND" if base is None else "DELTA",
                   m=m,b=b,locks=[],threshold=None,after=after,incumbent=base,step=1 if not after else 2)
            pr=encoding.construct(p,a,o,plan,book,physical=m+p["n"])
            pr.request(q)
            assert pr.scope==m+p["n"]
            ref=encoding.construct(src,a,o,plan,book,physical=m+p["n"])
            active.predicate(ref,q)
            assert ref.c.descriptor()==pr.c.descriptor()
            value=truth(pr)
            best=max((r[1] for r in pool if active.accepts(r,q)),default=None)
            model.same(value,best,"feasible and optimum")
            return value
        for cell in db["cells"]:
            m,b=cell["m"],cell["b"]
            old[m,b]=gain=evaluate(m,b)
            assert gain==cell["gains"]
            cert=active_bounds.outside(f,m,b,gain,True)
            model.same(cert,active.exterior(f,m,b,gain,True),"residual")
            for k,v,_,graph in pool:
                count=len(graph["nodes"])-p["n"]
                part="X" if count>m else "Y" if k>b else None
                if part:
                    x=cert[part]
                    assert x["reason"]!="EMPTY"
                    assert all(hi is None or score<=hi for score,hi in zip(v,x["upper"],strict=True))
                    assert x["reason"]=="OPEN" or list(v)<=gain
                if gain is not None and cert["competitive"] is not None and list(v)>=gain:
                    assert count<=cert["competitive"][int(list(v)>gain)]
            cells+=1
        for item in db["transitions"]:
            gain=evaluate(*item["new"],item["old"])
            assert (gain is not None)==item["satisfiable"]
            steps+=1
        print(name,mode,implicit,len(pool),len(old),len(db["transitions"]))
    assert (cells,steps)==(168,333)
    print("Macro exhaustive circuits",cells,steps)


if __name__=="__main__":main(Path(sys.argv[1]))
