"""Necessary conditions on a single activated reachable-pair reward (B01--B09)."""
from collections import defaultdict
from itertools import product

from .frontend import BINARY
from .relations import operands


class Unresolved(Exception):
    pass


class Projection:
    """Use typed occurrence identities, retaining only a positive hard fragment."""
    def __init__(self,p,a):
        self.p=p
        self.names=a["aliases"]
        self.base=set(self.names.values())
        self.fixed=self.base|{f"x{i}" for i in range(p["n"])}
        self.root=None
        self.remaining=8192
        self.a=a

    def expand(self,t,owner,env,qualified=False):
        self.remaining-=1
        if self.remaining<0:raise OverflowError
        op,idx,arg=t[:3]
        if op=="id":
            formal=self.p["bindings"].get(str(idx))
            if formal is not None:return env.get(formal)
            if owner and arg=="this":return self.names[owner]
            if owner and not qualified and arg in {"l","r"}:
                return (".",self.names[owner],arg)
            return self.names.get(arg,arg)
        if op=="call":
            values=[self.expand(node,owner,env) for node in t[3]]
            if arg not in self.p["defs"]:return (arg,*values)
            _,formals,_,expr=self.p["defs"][arg]
            keys=(i for ids,_,_,_ in formals for i in ids)
            return self.expand(expr,"",dict(zip(keys,values,strict=True)))
        if op in {"*","no","not"}:return op,self.expand(arg,owner,env)
        if op in {"&","->","+","=","!=",".","in","notin"}:
            return op,self.expand(arg,owner,env),self.expand(t[3],owner,env,op==".")
        return None

    def name(self,x):
        if x=="root":return self.root
        if x in self.fixed:return x

    def targets(self,goal,term):
        if term["kind"]=="retain-pairs":
            rows=term["keys"]
        else:
            if not goal or goal[0]!="&":raise Unresolved
            rows=[]
            for i in (1,2):
                op=goal[i]
                if isinstance(op,tuple) and op[0]=="subDAG" and (
                        op[1]=="root" or self.root and self.name(op[1])==self.root):
                    stack=[goal[3-i]]
                    while stack:
                        t=stack.pop()
                        if not isinstance(t,tuple):raise Unresolved
                        if t[0]=="+":stack.extend(t[1:])
                        elif t[0]=="->":rows.append(t[1:])
                        else:raise Unresolved
                    break
        if not rows:raise Unresolved
        pairs=set()
        for x,y in rows:
            u,v=self.name(x),self.name(y)
            if u is None or v is None:raise Unresolved
            pairs.add((u,v))
        return sorted(pairs)

    def port(self,e):
        if isinstance(e,tuple) and e[0]=="." and self.name(e[1]) in self.base and e[2] in ("l","r"):
            return [self.name(e[1]),e[2]]

    def consequence(self,e):
        if not isinstance(e,tuple):return
        if e[0]=="not":
            if not isinstance(e[1],tuple) or e[1][0] not in ("in","="):return
            e=(dict(inclusion="notin",equal="!=")["equal" if e[1][0]=="=" else "inclusion"],*e[1][1:])
        if e[0] not in {"in","=","!=","notin"}:return
        op,x,y=e
        u,v=self.name(x),self.name(y)
        positive=op in {"=","in"}
        if positive and u and v:return ["identity",u,v]
        if op in {"in","notin"} and u and isinstance(y,tuple) and y[0]==".":
            if (y[1]=="root" or self.root and self.name(y[1])==self.root) and y[2] in (
                    ("*",("+","r","l")),("*",("+","l","r"))):
                return ["reach" if positive else "away",u]
        left,right=self.port(x),self.port(y)
        if right and u:return ["fix" if positive else "ban",*right,u]
        if op in {"=","!="} and left:
            if v:return ["fix" if positive else "ban",*left,v]
            if right and left[0]==right[0] and left!=right:
                return ["same" if positive else "different",left[0]]

    def identify(self,term):
        parts=[]
        value=None
        for _,_,owner,node in self.p["facts"]:
            for x in operands(node):
                if x[0]=="maxsome" and ["source",x[1],owner]==term["origin"]:
                    value=self.expand(x[3],owner,{})
                    continue
                e=self.expand(x,owner,{})
                parts.append((x[1],e))
                if self.root is None and isinstance(e,tuple) and e[0] in ("=","in"):
                    if e[1]=="root":self.root=self.name(e[2])
                    if e[2]=="root":self.root=self.name(e[1])
        pairs=self.targets(value,term)
        rules,opaque=[],[]
        for pos,e in parts:
            consequence=self.consequence(e)
            if consequence:rules.append([pos,*consequence])
            else:opaque.append(pos)
        source=term["origin"][0]=="source"
        return dict(enabled=True,origin=term["origin"],priority=term["priority"],instance=[],active=True,
                    span=self.p["spans"][term["origin"][1]] if source else None,nonempty=source,
                    root=self.root,aliases=self.names,pairs=pairs,P=len(pairs),rules=rules,opaque=opaque)

    def arity(self,u):
        if u not in self.base:return 0
        return 1+int(self.a["types"][u] in BINARY)

    def tables(self,s):
        by=defaultdict(set)
        for u,v in s["pairs"]:by[u].add(v)
        parents=sorted(by)
        arities={u:self.arity(u) for u in parents}
        reach={self.root}
        fixed=defaultdict(list)
        local=defaultdict(list)
        for _,kind,u,*args in s["rules"]:
            if kind=="reach":reach.add(u)
            if kind=="fix":fixed[u].append(args[1])
            local[u].append((kind,args))
        stack=list(reach)
        while stack:
            for child in fixed[stack.pop()]:
                if child not in reach:
                    reach.add(child)
                    stack.append(child)
        hereditary=(self.root in self.base and not self.p["optional"] and not s["opaque"]
                    and set(by)==self.base and all(len(by[u])==arities[u] for u in parents))
        curtailed=len(parents)*(len(self.fixed)+2)**2>200000
        result=[]
        possible=set()
        required=set()
        costs={0:0}
        capacity=0
        for u in parents:
            if curtailed:
                possible.update((u,v) for v in by[u])
                capacity+=min(arities[u],len(by[u]))
                continue
            children=[self.fixed-{u}|{0,1} for _ in range(arities[u])]
            allowed={True} if u in reach else {True,False}
            relations=set()
            for kind,args in local[u]:
                if kind=="away":allowed.discard(True)
                if kind in ("same","different"):relations.add(kind)
                if kind in ("fix","ban"):
                    index="lr".index(args[0])
                    if index<len(children):
                        if kind=="fix":children[index].intersection_update([args[1]])
                        else:children[index].discard(args[1])
                    elif kind=="fix":allowed.clear()
            options=set()
            must=by[u].copy()
            may=set()
            for assignment in product(*children):
                distinct=len(set(assignment))==2
                if ("same" in relations and len(assignment)!=2 or
                    "same" in relations and distinct or
                    "different" in relations and len(assignment)==2 and not distinct):continue
                for active in allowed:
                    hit=by[u].intersection(assignment) if active else set()
                    must.intersection_update(hit)
                    may.update(hit)
                    options.add((len(hit),int(distinct)))
            if not options:return dict(enabled=False,reason="empty-relaxation")
            possible.update((u,x) for x in may)
            required.update((u,x) for x in must)
            capacity+=min(len(may),arities[u])
            result.append(dict(parent=u,label=self.a["types"].get(u,"AP"),arity=arities[u],
                               reachable=u in reach,options=sorted(options)))
            new={}
            for j,price in costs.items():
                for reward,delta in options:
                    k=j+reward
                    if k not in new or new[k]>price+delta:new[k]=price+delta
            costs=new
        if curtailed:costs={}
        return s|dict(parents=parents,p=len(parents),hereditary=hereditary,internal=len(self.base),
                      required=sorted(required),possible=sorted(possible),table=result,truncated=curtailed,
                      frontier=sorted(costs.items()),capacity=capacity,
                      lower=max(len(required),int(s["nonempty"]),min(costs,default=0)),
                      upper=min(s["P"],len(possible),capacity,2*(self.a["effective"]-self.p["n"]),
                                max(costs,default=s["P"])))


def analysis(p,a,terms):
    rewards=[t for t in terms if t["origin"]!=["default"]]
    if len(rewards)!=1 or rewards[0]["priority"]<=0 or rewards[0]["kind"] not in {"maxsome","retain-pairs"}:
        return dict(enabled=False,reason="general-order")
    view=Projection(p,a)
    try:return view.tables(view.identify(rewards[0]))
    except Unresolved:return dict(enabled=False,reason="unproved-instance")
    except (OverflowError,RecursionError):return dict(enabled=False,reason="expansion-limit")


def ceiling(f,m):
    s=f["retention"]
    return min(s["upper"],2*m,f.get("transferred",s["P"]))


def price(f,t,mu):
    s=f["retention"]
    prices=[cost for count,cost in s["frontier"] if count>=t]
    d=max(min(prices) if prices else 0,f["D"])
    lo=max(f["E"],mu+d,t+max(0,mu-s["p"]))
    return lo,min(lo-d,lo-t+s["p"])


def layer(f,base,m,mu,t,capped):
    s=f["retention"]
    lo,limit=price(f,t,mu)
    return dict(base=base,t=t,mu=mu,minimum=lo,cap=lo if capped else None,
                maxLive=min(m,limit) if capped else m,full=t==s["P"],equal=capped and t==lo,
                membership=len(s["pairs"]),parents=f["proofIds"],upper=ceiling(f,m))


def address_checks(s,b,pr,bits):
    """B08. Only known necessary incidences imply slot inequalities."""
    named=set(s["aliases"].values())
    forced=set(s["pairs"]) if b["full"] else set(s["required"])
    if b["equal"] and s["root"]:
        parents=defaultdict(list)
        for pair in s["pairs"]:parents[pair[1]].append(pair)
        for u in named-{s["root"]}:
            if len(parents[u])==1:forced.add(parents[u][0])
    if not b["full"]:
        for pair,w in zip(s["pairs"],bits):
            if pair in forced:yield w
    if len(named)>128:return
    below=defaultdict(set)
    for u,v in forced:
        if u in named and v in named:below[u].add(v)
    for u in sorted(named):
        pending=list(below[u])
        while pending:
            v=pending.pop()
            unseen=below[v]-below[u]
            below[u].update(unseen)
            pending.extend(unseen)
    for u in sorted(named):
        low=len(below[u])
        top=b["maxLive"]-sum(u in below[x] for x in named)
        for (i,),bit in pr.v[u].items():
            if not low<=i-pr.p["n"]<top:yield -bit
