"""A01--A04, A10. All inputs to this analysis precede physical grounding."""
from .frontend import BINARY,OBJECTIVE
from .relations import operands


def derive(p,a,bd,options):
    total=a["effective"]
    C=total-p["n"]
    alias=a["aliases"]
    bases=set(alias.values())
    binary=sum(a["types"][k] in BINARY for k in bases)
    target=bd["ceiling"]
    if options["search"]=="fixed":
        target=min(target,options["b"])
    endpoints=set(alias).union(p["optional"],{"root"},(f"x{i}" for i in range(p["n"])))

    def free(node):
        if node[0]=="id" and str(node[1]) not in p["bindings"]:
            return node[2]

    def pair_set(node):
        stack=[node]
        keys=set()
        while stack:
            x=stack.pop()
            if x[0]=="+":
                stack.extend(x[2:])
            elif x[0]=="->":
                u,v=map(free,x[2:])
                if u not in endpoints or v not in endpoints: return None
                keys.add((alias.get(u,u),alias.get(v,v)))
            else:
                return None
        return sorted(keys)

    def upper(node):
        if node[0]=="&":
            l,r=map(upper,node[2:])
            return r if l[0] is None or (r[0] is not None and r[0]<l[0]) else l
        if node[0]=="call" and node[2]=="subDAG": return 2*C,None
        op=free(node)
        if op in p["ops"]: return min(C,a["signatures"][op]["cap"]),None
        ids=pair_set(node)
        return (None,None) if ids is None else (len(ids),ids)

    terms=[]
    ceilings={}
    def add(origin,priority,kind,sign,value,instances=1,keys=None):
        # None is +infinity and survives addition. Negative quantities
        # use the lower bound zero on the unsigned cardinality.
        hi=0 if sign<0 else None if value is None else value*instances
        terms.append(dict(origin=origin,priority=priority,kind=kind,direction=sign,
                          instances=instances,upper=hi,keys=keys))
        old=ceilings.get(priority,0)
        ceilings[priority]=None if old is None or hi is None else old+hi

    def collect(t,owner,depth):
        op=t[0]
        if op in OBJECTIVE:
            cap,ids=upper(t[3])
            add(["source",t[1],owner],t[2],op,1 if op=="maxsome" else -1,cap,total**depth,ids)
        elif op=="qall":
            collect(t[3],owner,depth+sum(len(group[0]) for group in t[2]))
        elif op in ("and","if","implies"):
            for part in t[2:] if op=="and" else t[3:]:
                collect(part,owner,depth)

    distinct=[]
    for i,rank,owner,expr in p["facts"]:
        if rank is not None:
            for j,_ in enumerate(operands(expr)):
                add(["soft",i,j],rank,"soft",1,1)
        else:
            collect(expr,owner,0)
            if not owner:
                for h in operands(expr):
                    if h[0]=="no" and h[2][0]=="&" and tuple(map(free,h[2][2:])) in (("l","r"),("r","l")):
                        distinct.append(h[1])
    if not options["findAny"]:
        add(["default"],0,"minsome" if bd["needEdge"] else "softno",-1,0)
    start=max(ceilings,default=0)
    for i,j in enumerate(reversed(p["objectives"]),1):
        op=j["kind"]
        keys=None
        if op.startswith("retain"):
            keys=sorted({(alias.get(k[0],k[0]),*k[1:-1],alias.get(k[-1],k[-1])) for k in j["items"]})
            hi=len(keys)
        elif op=="max-count": hi=min(C,a["signatures"][j["op"]]["cap"])
        else: hi=0
        add(["json",i],start+i,op,-1 if op.startswith("min") else 1,hi,keys=keys)
    ranks=sorted(ceilings,reverse=True)
    d=bd["L"]-1
    if distinct: d=max(d,binary,bd["low"])
    return dict(C=C,scope=a["request"],target=target,low=bd["low"],mandatory=len(bases),
                binaryBases=binary,distinct=distinct,U=bd["Uall"],d=d,operators=bool(p["ops"]),
                need=int(bd["needEdge"]),cost=not options["findAny"],terms=terms,
                ranks=ranks,upper=[ceilings[k] for k in ranks],uses=list(range(len(bd["facts"]))),
                impossible=bd["conflict"] or bd["low"]>target)


def floor(f):
    return max(f["need"],f["mandatory"]+f["d"],f["low"]+f["U"]+f["d"])


def optimistic(f,edge):
    gains=f["upper"].copy()
    if f["cost"] and gains[-1] is not None:
        gains[-1]-=edge
    return gains


def excludes(vector,gains):
    for hi,value in zip(vector,gains,strict=True):
        if hi is None: return False
        if hi!=value: return hi<value
    return True


def outside(f,m,b,gains,enhanced):
    def residual(empty,lo):
        edge=max(lo,floor(f))
        upper=optimistic(f,edge)
        reason="OPEN"
        if empty:
            reason="EMPTY"
        elif gains is not None and (enhanced or not gains) and excludes(upper,gains):
            reason="BOUND"
        return dict(edge=edge,upper=upper,reason=reason)
    caps=None
    if (gains and f["cost"] and gains[:-1]==f["upper"][:-1] and
            f["upper"][-1] is not None):
        edges=f["upper"][-1]-gains[-1]
        caps=[min(f["C"],edges-f["d"]-delta) for delta in (0,1)]
    crossed=b+1+f["U"]
    d=max(f["d"],b+1) if f["distinct"] else f["d"]
    return dict(competitive=caps,
                X=residual(m>=f["C"] or not f["operators"],m+1+f["d"]),
                Y=residual(b>=f["target"] or crossed>m,crossed+d))


def evidence(proof):
    """Serialize derived integers without imposing the decimal text limit."""
    if isinstance(proof,dict):
        return {k:evidence(v) for k,v in proof.items()}
    if isinstance(proof,(tuple,list)):
        return list(map(evidence,proof))
    if type(proof) is int and proof.bit_length()>13600:
        return hex(proof)
    return proof
