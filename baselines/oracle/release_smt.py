"""Independent unrestricted-order adjacency and simultaneous lasso equations.

This backend uses raw trace lengths. It permits both forward and backward
arcs, excludes cycles explicitly and never consumes JVM projection data.
"""
from release.frontend import BINARY


def adjacency(c,p,a,v):
    size=a["effective"]
    for i in range(p["n"],size):
        on=c.variable(f"live/{i}")
        v["DAGNode"][i,]=on
        c.add(f"packed/{i}",c.any((-on,v["DAGNode"][i-1,])))
        for op in p["ops"]:
            v[op][i,]=c.variable(f"class/{op}/{i}")
        c.unique(f"type/{i}",(v[op][i,] for op in p["ops"]),on)
    for i in range(p["n"],size):
        for role in ("l","r"):
            used=v["DAGNode"][i,] if role=="l" else c.any(v[o][i,] for o in p["ops"] if o in BINARY)
            cells=[]
            for j in range(size):
                if i==j: continue
                bit=c.variable(f"arc/{role}/{i}/{j}")
                cells.append(bit)
                v[role][i,j]=bit
                c.add(f"range/{role}/{i}/{j}",c.any((-bit,v["DAGNode"][j,])))
            c.unique(f"ports/{role}/{i}",cells,used)


def equations(c,p,a,v,paths):
    domain=range(a["effective"])
    c.add("acyclic",-c.any(paths.get((i,i),-1) for i in domain))
    for k,(pol,j,raw) in enumerate(p["traces"]):
        times=range(len(raw))
        truth={(i,h):(1 if raw[h][i]=="1" else -1) if i<p["n"] else
               c.variable(f"valuation/{k}/{i}/{h}") for i in domain for h in times}
        for i in range(p["n"],len(domain)):
            def image(role,h):
                return c.any(c.all((v[role].get((i,t),-1),truth[t,h])) for t in domain)
            left,right=([image(role,h) for h in times] for role in ("l","r"))
            for h in times:
                later=h+1 if h+1<len(raw) else j
                future=range(min(h,j),len(raw))
                x,y=left[h],right[h]
                def denote(o):
                    if o=="Neg": return -x
                    if o=="X": return left[later]
                    if o=="G": return c.all(left[t] for t in future)
                    if o=="F": return c.any(left[t] for t in future)
                    if o=="Or": return c.any((x,y))
                    if o=="And": return c.all((x,y))
                    if o=="Imply": return c.any((-x,y))
                    if o!="Until": raise ValueError(o)
                    recurse=c.any((y,c.all((x,truth[i,later]))))
                    return c.all((recurse,c.any(right[t] for t in future)))
                test=c.any(c.all((v[o][i,],denote(o))) for o in p["ops"])
                c.add(f"time/{k}/{i}/{h}",c.same(truth[i,h],test))
        root=c.any(c.all((v["root"][i,],truth[i,0])) for i in domain)
        c.add(f"classification/{k}",root if pol else -root)
