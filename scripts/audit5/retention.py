"""Second interpretation of B01--B09 from the audit reader's declarations."""
from itertools import product
from .source import BINARY, conjuncts, check


def recognize(p,a,terms):
    rewards=[x for x in terms if x["origin"]!=["default"]]
    if len(rewards)!=1 or rewards[0]["kind"] not in ("maxsome","retain-pairs") or rewards[0]["priority"]<=0:
        return dict(enabled=False,reason="general-order")
    prize=rewards[0]
    aliases=a["aliases"]
    named=set(aliases.values())
    objects=named|{f"x{i}" for i in range(p["n"])}
    visits=0

    def read(e,env,owner,field=False):
        nonlocal visits
        visits+=1
        if visits>8192: raise OverflowError
        op,i,x,*ys=e
        if op=="id":
            if str(i) in p["bindings"]: return env.get(p["bindings"][str(i)])
            if x=="this" and owner:return aliases[owner]
            if x in ("l","r") and owner and not field:return (".",aliases[owner],x)
            return aliases.get(x,x)
        if op=="call":
            args=[read(t,env,owner) for t in ys[0]]
            if x in p["defs"]:
                _,groups,_,body=p["defs"][x]
                return read(body,dict(zip([j for g in groups for j in g[0]],args)),"")
            return (x,*args)
        if op in ("+","->","&","=","!=","in","notin",".","*","not","no"):
            return (op,read(x,env,owner),*(read(y,env,owner,op==".") for y in ys))
        return None

    items=[]
    goal=None
    origin=prize["origin"]
    src=origin[0]=="source"
    for token,rank,owner,t in p["facts"]:
        for v in conjuncts(t):
            if v[0]=="maxsome" and origin==["source",v[1],owner]:
                goal=read(v[3],{},owner)
            else: items.append((v[1],read(v,{},owner)))
    roots=[]
    for _,expr in items:
        if expr and expr[0] in ("=","in") and "root" in expr[1:]:
            roots.extend(k for k in expr[1:] if k in objects)
    root=roots[0] if roots else None

    def obj(z):
        return root if z=="root" else z if z in objects else None

    if src:
        if not goal or goal[0]!="&":raise LookupError
        old=None
        for path,candidate in (goal[1:],goal[1:][::-1]):
            if type(path)==tuple and path[0]=="subDAG" and (path[1]=="root" or root and root==obj(path[1])):
                old=candidate
        def edges(t):
            if not t or type(t)!=tuple:raise LookupError
            if t[0]=="+":
                yield from edges(t[1])
                yield from edges(t[2])
            elif t[0]=="->":yield (obj(t[1]),obj(t[2]))
            else:raise LookupError
        R=set(edges(old))
    else:
        R={(obj(u),obj(v)) for u,v in prize["keys"]}
    if not R or any(None in pair for pair in R):raise LookupError

    def role(z):
        if type(z)==tuple and z[0]=="." and obj(z[1]) in named and z[2] in ("l","r"):
            return obj(z[1]),z[2]

    def hard(t):
        if not t:return
        if t[0]=="not" and t[1] and t[1][0] in ("in","="):
            t=(("notin" if t[1][0]=="in" else "!="),*t[1][1:])
        if t[0] not in ("in","=","!=","notin"):return
        op,x,y=t
        if op in ("=","in") and obj(x) and obj(y):return ["identity",obj(x),obj(y)]
        if op in ("in","notin") and obj(x) and type(y)==tuple and y[0]=="." and (
                y[1]=="root" or root and obj(y[1])==root) and y[2] in (
                ("*",("+","l","r")),("*",("+","r","l"))):
            return ["reach" if op=="in" else "away",obj(x)]
        if op in ("=","!=") and role(x) and role(y) and role(x)[0]==role(y)[0] and role(x)[1]!=role(y)[1]:
            return ["same" if op=="=" else "different",role(x)[0]]
        if role(y) and obj(x):
            return ["fix" if op in ("in","=") else "ban",*role(y),obj(x)]
        if role(x) and obj(y) and op in ("=","!="):
            return ["fix" if op=="=" else "ban",*role(x),obj(y)]

    rules=[]
    opaque=[]
    for pos,e in items:
        statement=hard(e)
        if statement:rules.append([pos,*statement])
        else:opaque.append(pos)
    parents=sorted({u for u,_ in R})
    live={x[2] for x in rules if x[1]=="reach"}
    if root:live.add(root)
    for _ in range(len(named)):
        live.update(x[4] for x in rules if x[1]=="fix" and x[2] in live)
    arity={x:0 if x not in named else 1+int(a["types"][x] in BINARY) for x in objects}
    closed=bool(root in named and not opaque and not p["optional"] and set(parents)==named
                and all(sum(k==u for k,_ in R)==arity[u] for u in parents))
    refs=sorted(objects)+["$0","$1"]
    cutoff=len(parents)*len(refs)**2>200000
    rows=[]
    possible=set()
    forced=set()
    prices={0:0}
    for u in ([] if cutoff else parents):
        hits={v for k,v in R if k==u}
        instructions=[x[1:] for x in rules if x[2]==u]
        def obey(values,on):
            for op,_,*args in instructions:
                if op=="away" and on:return False
                if op in ("same","different") and (values.get("l")==values.get("r"))!=(op=="same"):return False
                if op in ("fix","ban") and (values.get(args[0])==args[1])!=(op=="fix"):return False
            return True
        must=set(hits)
        choices=set()
        for kids in product([v for v in refs if u!=v],repeat=arity[u]):
            for on in [True] if u in live else [False,True]:
                if not obey(dict(zip("lr",kids)),on):continue
                kept=hits.intersection(kids) if on else set()
                possible.update((u,v) for v in kept)
                must &= kept
                choices.add((len(kept),int(len(set(kids))>1)))
        if not choices:return dict(enabled=False,reason="empty-relaxation")
        forced.update((u,v) for v in must)
        rows.append(dict(parent=u,label=a["types"].get(u,"AP"),arity=arity[u],
                         reachable=u in live,options=sorted(choices)))
        costs={}
        for x,y in product(prices.items(),choices):
            j=x[0]+y[0]
            costs.setdefault(j,[]).append(x[1]+y[1])
        prices={j:min(w) for j,w in costs.items()}
    if cutoff:
        possible=set(R)
        prices={}
    capacity=sum(min(arity[u],sum(k==u for k,_ in possible)) for u in parents)
    low=max(int(src),len(forced),min(prices,default=0))
    high=min(2*(a["effective"]-p["n"]),capacity,len(possible),max(prices,default=len(R)))
    return dict(enabled=True,origin=origin,priority=prize["priority"],instance=[],active=True,
        span=p["spans"][origin[1]] if src else None,nonempty=src,root=root,aliases=aliases,
        pairs=sorted(R),P=len(R),parents=parents,p=len(parents),rules=rules,opaque=opaque,
        required=sorted(forced),possible=sorted(possible),table=rows,truncated=cutoff,
        frontier=sorted(prices.items()),lower=low,upper=high,capacity=capacity,
        hereditary=closed,internal=len(named))


def derive(p,a,terms):
    try:return recognize(p,a,terms)
    except LookupError:return dict(enabled=False,reason="unproved-instance")
    except (RecursionError,OverflowError):return dict(enabled=False,reason="expansion-limit")


def cost(f,t,mu):
    s=f["retention"]
    extra=max(f["D"],min((d for j,d in s["frontier"] if j>=t),default=0))
    e=max(mu+extra,f["E"],t+max(0,mu-s["p"]))
    return e,min(e-extra,s["p"]+e-t)


def scope_bound(f,m):
    x=f["retention"]
    return min(2*m,x["upper"],f.get("transferred",x["P"]))


def layer(f,m,base,t,cap,past):
    s=f["retention"]
    mu=max(f["M"],f["k"]+1,past+1 if past is not None else 0)
    lo,width=cost(f,t,mu)
    return dict(base=base,t=t,mu=mu,minimum=lo,cap=lo if cap else None,
                maxLive=min(width,m) if cap else m,full=t==s["P"],equal=cap and lo==t,
                membership=s["P"],parents=f["proofIds"],upper=scope_bound(f,m))


def propagate(pr,s,b):
    """Reconstruct ordered definitions independently of Program.query_literals."""
    c=pr.c
    links=pr.edge
    out=[]
    bits=[]
    for u,v in s["pairs"]:
        witnesses=[]
        for (i,j),edge in links.items():
            witnesses.append(c.all([edge,pr.v[u].get((i,),-1),pr.v[v].get((j,),-1),pr.reach.get((i,),-1)]))
        bits.append(c.any(witnesses))
    out.extend(bits if b["full"] else [c.at_least(bits,b["t"])])
    if b["cap"] is not None:
        out.append(-c.at_least(links.values(),1+b["cap"]))
        out.append(-c.at_least([pr.v["DAGNode"][j,] for j in range(pr.p["n"],pr.scope)],1+b["maxLive"]))
    if b["equal"]:
        for (i,j),edge in links.items():
            alternatives=[c.all([pr.v[u].get((i,),-1),pr.v[v].get((j,),-1)]) for u,v in s["pairs"]]
            out.append(c.any([-edge,c.all([pr.reach.get((i,),-1),c.any(alternatives)])]))
    # A required operator has an outgoing edge. Under equality it must be
    # reached, so a unique possible predecessor of a nonroot must occur.
    required=set(s["aliases"].values())
    necessary=set(s["pairs"] if b["full"] else s["required"])
    if b["equal"] and s["root"]:
        for v in required-{s["root"]}:
            entering=[x for x in s["pairs"] if x[1]==v]
            if len(entering)==1:necessary.add(entering[0])
    if b["equal"] or b["full"]:
        for edge,literal in zip(s["pairs"],bits):
            if edge in necessary and not b["full"]:out.append(literal)
        direct={(u,v) for u,v in necessary if u in required and v in required}
        if len(required)<=128:
            for middle in sorted(required):
                direct|={(x,y) for x,z in direct if z==middle for w,y in direct if w==middle}
            for u in sorted(required):
                before=sum(x==u for x,y in direct)
                after=sum(y==u for x,y in direct)
                for (j,),flag in pr.v[u].items():
                    if not before<=j-pr.p["n"]<b["maxLive"]-after:out.append(-flag)
    return out


def transfer(f,previous,index,m,sid,history):
    s=f["retention"]
    if not s["hereditary"] or m<s["internal"] or previous and previous["gains"] is not None:return
    decision=history[-1]
    b=decision["query"]["layer"]
    if not b["full"] or b["cap"] is None or b["cap"]<s["P"]:return
    check(decision["status"]=="UNSAT","transfer premise")
    return dict(step=index,m=m,session=sid,parent=f["proofIds"][-1],P=s["P"],
                bound=s["P"]-1,projectedCost=s["P"],source=len(history),
                query=decision["query"],checkedNs=decision["checkedNs"],chain=decision["chain"])
