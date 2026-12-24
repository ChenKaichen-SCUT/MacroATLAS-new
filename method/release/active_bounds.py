"""A01--A04, A10. All inputs to this analysis precede physical grounding."""
from .frontend import OBJECTIVE
from . import retention
from .relations import operands


def derive(p,a,bd):
    total=a["effective"]
    C=total-p["n"]
    alias=a["aliases"]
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

    for i,rank,owner,expr in p["facts"]:
        if rank is not None:
            for j,_ in enumerate(operands(expr)):
                add(["soft",i,j],rank,"soft",1,1)
        else:
            collect(expr,owner,0)
    add(["default"],0,"minsome",-1,0)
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
    return dict(retention=retention.analysis(p,a,terms),C=C,scope=a["request"],M=bd.get("M"),D=bd.get("D"),E=bd.get("E"),
                operators=bool(p["ops"]),impossible=bd["conflict"],terms=terms,ranks=ranks,
                upper=[ceilings[k] for k in ranks],proofIds=[bd["root"]])


def floor(f,h=0):
    return max(f["E"],max(f["M"],h,f.get("k",-1)+1)+f["D"])


def optimistic(f,edge):
    gains=f["upper"].copy()
    index=f["ranks"].index(0)
    if gains[index] is not None: gains[index]-=edge
    return gains


def region(f,h,area):
    edge=floor(f,h)
    return dict(edge=edge,h=h,k=f.get("k",-1),mu=max(h,f["M"],f.get("k",-1)+1),region=area,upper=optimistic(f,edge),proofIds=f["proofIds"])


def excludes(vector,gains):
    for hi,value in zip(vector,gains,strict=True):
        if hi is None: return False
        if hi!=value: return hi<value
    return True


def outside(f,m,gains):
    edge=floor(f,m+1)
    upper=optimistic(f,edge)
    certificate=region(f,m+1,"outside")
    if f["retention"]["enabled"]:
        t=retention.ceiling(f,f["C"])
        lo,_=retention.price(f,t,certificate["mu"])
        upper=[t,-lo]
        certificate.update(conditional=dict(t=t,minimum=lo),upper=upper)
    reason="OPEN"
    if m==f["C"] or not f["operators"]:
        reason="EMPTY"
    elif gains is not None and excludes(upper,gains):
        reason="BOUND"
    return certificate|dict(reason=reason)


def evidence(proof):
    """Serialize derived integers without imposing the decimal text limit."""
    if isinstance(proof,dict):
        return {k:evidence(v) for k,v in proof.items()}
    if isinstance(proof,(tuple,list)):
        return list(map(evidence,proof))
    if type(proof) is int and proof.bit_length()>13600:
        return hex(proof)
    return proof
