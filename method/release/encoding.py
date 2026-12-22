"""Checked finite decision schema. P02, P03, P09 and P10."""
from .gates import Circuit
from .relations import Program
from .domain import normalize
from .frontend import BINARY


def skeleton(p):
    n=p["n"]
    fixed={f"x{i}":{(i,):1} for i in range(n)}
    fixed.update({o:{} for o in p["ops"]})
    fixed.update(Literal={(i,):1 for i in range(n)},DAGNode={(i,):1 for i in range(n)},l={},r={})
    return fixed


def bind(c,p,a,v,physical):
    n,B=p["n"],physical
    if a["impossible"]: c.add("inconsistent hierarchy",-1)
    for op in p["ops"]:
        c.add("capacity/"+op,-c.at_least(v[op].values(),a["signatures"][op]["cap"]+1))
    v["root"]={(i,):c.variable(f"root/{i}") for i in range(B)}
    c.unique("root",v["root"].values())
    for k,value in v["root"].items():
        c.add(f"root/active/{k[0]}",c.any((-value,v["DAGNode"].get(k,-1))))
    pool = {}
    names = {k:t for k,t in a["types"].items() if k==a["aliases"][k]}|p["optional"]
    for name,ty in names.items():
        v[name]={(i,):c.variable(f"identity/{name}/{i}") for i in range(n,B)}
        c.unique("bind/"+name,v[name].values(),None if name in p["optional"] else 1)
        for k,value in v[name].items():
            pool.setdefault(k,[]).append(value)
            c.add(f"type/{name}/{k[0]}",c.any((-value,v[ty].get(k,-1))))
    for k,values in pool.items():
        c.unique("injection/"+str(k[0]),values,None)
    for name,base in a["aliases"].items():
        v[name]=v[base]


def operation(c,op,l,r,j):
    h=len(l)
    suc=list(range(1,h))+[j]
    if op=="X": return [l[i] for i in suc]
    if op=="Neg": return [-b for b in l]
    if op=="Until":
        def step(i,tail):
            return c.any((r[i],c.all((l[i],tail))))
        # The first lap from bottom fixes the least entry (T07).
        entry=-1
        for i in range(h-1,j-1,-1):
            entry=step(i,entry)
        out=[entry]*h
        tail=entry
        for i in range(h-1,j,-1):
            tail=out[i]=step(i,tail)
        tail=entry
        for i in range(j-1,-1,-1):
            tail=out[i]=step(i,tail)
        return out
    if op in ("F","G"):
        table=[]
        for i in range(h):
            orbit=list(range(i,h))+list(range(j,i))
            table.append((c.all if op=="G" else c.any)(l[y] for y in orbit))
        return table
    if op=="And": return [c.all(pair) for pair in zip(l,r)]
    if op=="Or": return [c.any(pair) for pair in zip(l,r)]
    if op!="Imply": raise ValueError(op)
    return [c.any((-x,y)) for x,y in zip(l,r)]


def slots(c,p,v,w):
    """One real object per occupied position. No elided intermediate vertex."""
    n=p["n"]
    for i in range(n,w):
        for op in p["ops"]:
            v[op][i,]=c.variable(f"label/{i}/{op}")
    for i in range(n,w):
        labels=[v[op][i,] for op in p["ops"]]
        c.unique(f"label/{i}",labels,None)
        live=v["DAGNode"][i,]=c.any(labels)
        c.add(f"prefix/{i}",c.any((-live,v["DAGNode"][i-1,])))
        for role in "lr":
            need=[v[op][i,] for op in p["ops"] if role=="l" or op in BINARY]
            if not need: continue
            choices=[]
            for j in range(i):
                bit=v[role][i,j]=c.variable(f"port/{i}/{role}/{j}")
                choices.append(bit)
                c.add(f"address/{i}/{role}/{j}",c.any((-bit,v["DAGNode"][j,])))
            c.unique(f"port/{i}/{role}",choices,c.any(need))


def temporal(c,p,v,physical):
    before=len(c.defs)
    for sample,(sign,j,rows) in enumerate(normalize(p["traces"])):
        ticks=range(len(rows))
        result=[[1 if s[i]=="1" else -1 for s in rows] for i in range(p["n"])]
        for i in range(p["n"],physical):
            def child(side,src):
                return [c.any(c.all((v[side].get((src,k),-1),result[k][h])) for k in range(src)) for h in ticks]
            left,right=child("l",i),child("r",i)
            choices=[(v[o][i,],operation(c,o,left,right,j)) for o in p["ops"]]
            result.append([c.any(c.all((tag,vals[h])) for tag,vals in choices) for h in ticks])
        hit=c.any(c.all((select,result[u][0])) for (u,),select in v["root"].items())
        c.add("sample/"+str(sample),hit if sign else -hit)


    c.temporal_count=len(c.defs)-before


def construct(p,a,physical,checkpoint=None):
    if not p["n"]<=physical<=a["effective"]:
        raise ValueError("physical width")
    from .rectangles import limits
    c=Circuit(checkpoint,limits()["GATE_LIMIT"])
    v=skeleton(p)
    slots(c,p,v,physical)
    bind(c,p,a,v,physical)
    program=Program(c,p,v)
    temporal(c,p,v,physical)
    return program


def recover(program,a,bit):
    c,p,v = program.c,program.p,program.v
    def indices(rel):
        return [i for (i,),x in rel.items() if bit(x)]
    active=indices(v["DAGNode"])
    if sorted(active)!=list(range(len(active))):
        raise ValueError("sparse slots")
    labels={i:o for o in p["ops"] for i in indices(v[o])}
    nodes=[]
    for i in range(len(active)):
        args=[dst for side in "lr" for (src,dst),b in v[side].items() if src==i and bit(b)]
        nodes.append([labels.get(i,f"x{i}"),args])
    names={k:next(iter(indices(v[k])),None) for k in a["types"]|p["optional"]}
    return dict(nodes=nodes,root=indices(v["root"])[0],names=names),program.measures(bit)
