"""Independent recognition rules for finite prefix certificates. No producer imports."""
from .source import check, conjuncts, GOALS, UNARY, BINARY
from . import retention as ret
VERSION="prefix-cnf-4-retention"


def build_id():
    from pathlib import Path
    from .source import sha
    home=Path(__file__).resolve().parents[2]/"method"/"release"
    return sha("".join(p.name+":"+sha(p.read_bytes())+"\n" for p in sorted(home.glob("*.py"))).encode())


def limits():
    return dict(GATE_LIMIT=2000000,MATRIX_BYTES=33554432,PORT_BITS=1000000)


def derive(p,a,bd):
    """Scalar proof from the independently typed input and rebuilt signature table."""
    bound=a["effective"]
    C=bound-p["n"]
    aliases=a["aliases"]
    atoms=set(aliases)|set(p["optional"])|{"root"}|{f"x{i}" for i in range(p["n"])}
    def var(t):
        if t[0]=="id" and str(t[1]) not in p["bindings"]:
            return t[2]
    def pairs(t):
        if t[0]=="+":
            return pairs(t[2])|pairs(t[3])
        if t[0]=="->":
            endpoints=[var(z) for z in t[2:]]
            if all(x in atoms for x in endpoints):
                return {tuple(aliases.get(x,x) for x in endpoints)}
        raise LookupError
    def ceiling(t):
        try:
            keys=pairs(t)
            return len(keys),sorted(keys)
        except LookupError:
            pass
        if t[0]=="&":
            choices=[ceiling(x) for x in t[2:]]
            return min(choices,key=lambda v:(v[0] is None,v[0]))
        if t[0]=="call" and t[2]=="subDAG":
            return 2*C,None
        if var(t) in p["ops"]:
            return min(C,a["signatures"][var(t)]["cap"]),None
        return None,None
    terms=[]
    def record(key,rank,op,cap,instances=1,keys=None):
        sign=1 if op in {"maxsome","soft","max-count","retain-pairs","retain-ports"} else -1
        terms.append(dict(origin=list(key),priority=rank,kind=op,direction=sign,keys=keys,
                          instances=instances,upper=0 if sign<0 else None if cap is None else instances*cap))
    for token,rank,owner,t in p["facts"]:
        if rank is not None:
            for index,_ in enumerate(conjuncts(t)):
                record(("soft",token,index),rank,"soft",1)
            continue
        stack=[(t,1)]
        while stack:
            expr,mult=stack.pop()
            if expr[0] in GOALS:
                cap,keys=ceiling(expr[3])
                record(("source",expr[1],owner),expr[2],expr[0],cap,mult,keys)
            elif expr[0]=="qall":
                for group in expr[2]:
                    for _ in group[0]: mult*=bound
                stack.append((expr[3],mult))
            elif expr[0] in {"and","implies","if"}:
                stack.extend((arg,mult) for arg in reversed(expr[2 if expr[0]=="and" else 3:]))
    record(("default",),0,"minsome",0)
    rank=max([0]+[item["priority"] for item in terms])
    first_json=len(terms)
    for pos,j in enumerate(p["objectives"]):
        i=len(p["objectives"])-pos
        keys=None
        if "items" in j:
            keys=sorted({tuple(aliases.get(k,k) if h in (0,len(row)-1) else k
                               for h,k in enumerate(row)) for row in j["items"]})
        record(("json",i),rank+i,j["kind"],len(keys) if keys is not None else
               min(C,a["signatures"][j["op"]]["cap"]) if "op" in j else 0,keys=keys)
    # Contributions follow ascending JSON identifiers, gain comparison descends.
    terms[first_json:]=sorted(terms[first_json:],key=lambda t:t["origin"][1])
    ranks=sorted({i["priority"] for i in terms},reverse=True)
    upper=[]
    for rank in ranks:
        vals=[t["upper"] for t in terms if t["priority"]==rank]
        upper.append(None if None in vals else sum(vals))
    return dict(scope=a["request"],C=C,M=bd.get("M"),D=bd.get("D"),E=bd.get("E"),
                operators=bool(p["ops"]),impossible=bd["conflict"],terms=terms,ranks=ranks,upper=upper,
                proofIds=[bd["root"]],retention=ret.derive(p,a,terms))


def region(f,h,area):
    k=f.get("k",-1)
    least=max(k+1,h,f["M"])
    edge=max(least+f["D"],f["E"])
    return dict(region=area,h=h,k=k,mu=least,edge=edge,proofIds=f["proofIds"],
                upper=[None if val is None else val-(edge if rank==0 else 0)
                       for rank,val in zip(f["ranks"],f["upper"],strict=True)])


def exterior(f,m,g):
    result=region(f,m+1,"outside")
    vec=result["upper"]
    if f["retention"]["enabled"]:
        t=ret.scope_bound(f,f["C"])
        lo,_=ret.cost(f,t,result["mu"])
        result.update(conditional=dict(t=t,minimum=lo))
        vec[:]=[t,-lo]
    reason="OPEN"
    if not f["operators"] or m==f["C"]:
        reason="EMPTY"
    elif g is not None:
        for u,v in zip(vec,g,strict=True):
            if u is None or u>v: break
            if u<v:
                reason="BOUND"
                break
        else: reason="BOUND"
    return result|dict(reason=reason)


def next_step(f,prev):
    if prev is None:
        return f["M"]
    check(prev["outside"]["reason"]=="OPEN","past coverage")
    return prev["m"]+1


def physical(p,a,q):
    n=p["n"]
    w=q["m"]+n
    check(n<=w<=a["effective"],"invalid prefix")
    roles=int(bool(p["ops"]))+int(bool(BINARY.intersection(p["ops"])))
    ports=roles*(w*(w-1)-n*(n-1))//2
    lim=limits()
    check(8*w*w<=lim["MATRIX_BYTES"] and ports<=lim["PORT_BITS"],"physical capacity")
    return dict(w=w,step=q["step"],slots=q["m"],estimatedPorts=ports,
                matrixBytes=8*w*w,semanticB=a["effective"])


def accepts(row,q):
    k,g,_,graph=row
    m=sum(bool(args) for label,args in graph["nodes"])
    if m>q["m"]: return False
    if q["after"] is not None:
        old=q["after"]
        if m<=old: return False
    if q["incumbent"] is not None and g<=tuple(q["incumbent"]): return False
    if q.get("layer"):
        b=q["layer"]
        if g[0]<b["t"] or b["cap"] is not None and -g[1]>b["cap"]:return False
    i=len(q["locks"])
    return g[:i]==tuple(q["locks"]) and (q["threshold"] is None or g[i]>=q["threshold"])


def predicate(pr,q,f):
    """Build expected literals without mutating the permanent fact list."""
    c=pr.c
    def ge(i,x):
        row=pr.levels[i]
        return c.at_least(row["bits"],row["shift"]+x)
    out=[c.all([ge(i,v),-ge(i,v+1)]) for i,v in enumerate(q["locks"])]
    if q["kind"]=="LEVEL":
        out.append(ge(len(out),q["threshold"]))
    if q["after"] is not None:
        out.append(c.at_least([pr.v["DAGNode"][j,] for j in range(pr.p["n"],pr.scope)],q["after"]+1))
    if q["incumbent"] is not None:
        wins,previous=-1,1
        for rank,x in enumerate(q["incumbent"]):
            above=ge(rank,1+x)
            wins=c.any([wins,c.all([previous,above])])
            previous=c.all([previous,ge(rank,x),-above])
        out.append(wins)
    if q["layer"] is not None:out.extend(ret.propagate(pr,f["retention"],q["layer"]))
    return out


def ceiling(f,i,lev):
    v=region(f,0,"global")["upper"][i]
    return lev["hi"] if v is None else min(v,lev["hi"])


def wire(value):
    if type(value) is int and value.bit_length()>13600:
        return format(value,"#x")
    if type(value) in (list,tuple):
        return [wire(x) for x in value]
    if type(value) is dict:
        return {k:wire(x) for k,x in value.items()}
    return value
