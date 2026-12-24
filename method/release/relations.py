"""Finite relational semantics with explicit activation (P02--P05).

A relation maps its possible tuples to membership literals, with false as
the missing value. A formula is a literal and an integer a four-bit list.
"""
from itertools import product
from .frontend import OBJECTIVE, identities


def rel(pairs):
    return {k:v for k,v in pairs if v!=-1}


def combine(c, items):
    buckets = {}
    for key,x in items:
        buckets.setdefault(key,[]).append(x)
    return rel((k,c.any(bits)) for k,bits in buckets.items())


def union(c,a,b):
    return combine(c,(*a.items(),*b.items()))


def product_join(c,a,b,join=True):
    return combine(c, ((u[:-1]+v[1:] if join else u+v,c.all((s,t)))
                       for u,s in a.items() for v,t in b.items() if not join or u[-1]==v[0]))


def closure(c,edge,domain):
    z = dict(edge)
    for k, in domain:
        rows = [(i,v) for (i,j),v in z.items() if j==k]
        cols = [(j,v) for (i,j),v in z.items() if i==k]
        for i,a in rows:
            for j,b in cols:
                z[i,j] = c.any((z.get((i,j),-1),c.all((a,b))))
    return rel(z.items())


def inverse(a):
    return {(j,i):v for (i,j),v in a.items()}


def operands(ast):
    if ast[0]=="and":
        yield from operands(ast[2])
        yield from operands(ast[3])
    else:
        yield ast


def atoms(nodes,root,names,ops):
    sets = {k:{} for k in ops}
    sets.update(Literal={},l={},r={},root={(root,):1})
    for i,(op,children) in enumerate(nodes):
        sets["Literal" if not children else op][i,]=1
        if not children:
            sets[op]={(i,):1}
        for side,dst in zip("lr",children):
            sets[side][i,dst]=1
    sets.update({name:{} if i is None else {(i,):1} for name,i in names.items()})
    sets["DAGNode"]={(i,):1 for i in range(len(nodes))}
    return sets


class Program:
    def __setattr__(self,k,v):
        if k in ("levels","terms","v","scope","c","sealed") and getattr(self,"sealed",False):
            raise TypeError("sealed program")
        object.__setattr__(self,k,v)

    def seal(self):
        from .gates import freeze
        self.levels=freeze(self.levels)
        self.terms=freeze(self.terms)
        self.v=freeze(self.v)
        self.sealed=True

    def __init__(self, c, p, tables):
        self.c,self.p,self.v = c,p,tables.copy()
        self.terms = {}
        self.scope = len(tables["DAGNode"])
        self.edge = union(c,tables["l"],tables["r"])
        self.plus = closure(c,self.edge,tables["DAGNode"])
        self.v.update(true=1,false=-1,none={},iden={(i,i):v for (i,),v in tables["DAGNode"].items()})
        self.star = union(c,self.plus,self.v["iden"])
        self.reach = product_join(c,tables["root"],self.star)
        for i,rank,owner,expr in p["facts"]:
            if rank is None:
                self.register(expr,owner,0)
                c.add(f"fact/{i}/{owner}",self.eval(expr,{},owner,1))
            else:
                for j,part in enumerate(operands(expr)):
                    self.credit(("soft",i,j),rank,1,"soft",part,1,[self.eval(part,{},owner,1)])
        self.credit(("default",),0,-1,"minsome","l+r",2*(self.scope-p["n"]),self.edge.values())
        c.add("implicit/nonempty",c.any(self.edge.values()))
        high = max([z["priority"] for z in self.terms.values()]+[0])
        for k,goal in enumerate(reversed(p["objectives"]),1):
            kind = goal["kind"]
            if kind=="min-size":
                bits = list(self.v["DAGNode"].values())
            elif kind.endswith("count"):
                bits = list(self.v[goal["op"]].values())
            else:
                bits = []
                # A singleton child denotes its parent's atom. Other base
                # names are injectively bound, absent handles score zero.
                # Do not rewrite a role even if a node is itself named 'L'.
                aliases=identities(p)[1]
                keys={(aliases.get(x[0],x[0]),*x[1:-1],aliases.get(x[-1],x[-1]))
                      for x in goal["items"]}
                for item in sorted(keys):
                    links = self.edge if len(item)==2 else self.v["r" if item[1]=="R" else "l"]
                    src,dst = self.v[item[0]],self.v[item[-1]]
                    bits.append(c.any(c.all((e,src.get((u,),-1),dst.get((v,),-1),self.reach.get((u,),-1)))
                                      for (u,v),e in links.items()))
            self.credit(("json",k),high+k,-1 if kind.startswith("min") else 1,kind,goal,len(bits),bits)
        self.levels = []
        for pr in sorted({z["priority"] for z in self.terms.values()},reverse=True):
            rows = [z for z in self.terms.values() if z["priority"]==pr]
            positive,negative = [],[]
            for row in rows:
                (positive if row["direction"]==1 else negative).extend(row["bits"])
            self.levels.append(dict(priority=pr,direction="MIN" if all(row["direction"]<0 for row in rows) else "MAX",
                                    bits=positive+[-x for x in negative],shift=len(negative),
                                    lo=-sum(min(len(z["bits"]),z["limit"]) for z in rows if z["direction"]<0),
                                    hi=sum(min(len(z["bits"]),z["limit"]) for z in rows if z["direction"]>0)))

    def credit(self, key, rank, direction, kind, expr, limit, bits):
        origin = key[0]
        i = key[1] if origin in ("soft","source") else None
        if origin=="default": domain="global"
        elif kind.startswith("retain"): domain="reachable"
        elif origin=="source": domain="expression"
        else: domain="global" if origin=="json" else "expression"
        if key not in self.terms:
            self.terms[key] = dict(origin=list(key),sourceSpan=self.p["spans"][i] if i is not None else None,
                                   priority=rank,direction=direction,kind=kind,expr=expr,
                                   evaluationDomain=domain,type="Boolean" if kind=="soft" else "set",
                                   nonempty=kind in ("minsome","maxsome"),aggregation="sum",limit=limit,bits=[])
        self.terms[key]["bits"].extend(bits)

    def register(self,x,owner,depth):
        op,i,y = x[:3]
        if op in OBJECTIVE:
            # The actual number of instantiated nonzero bits bounds the sum.
            self.credit(("source",i,owner),y,1 if op=="maxsome" else -1,op,x[3],0,[])
        elif op=="and":
            for z in x[2:]: self.register(z,owner,depth)
        elif op in ("implies","if"):
            for z in x[3:]: self.register(z,owner,depth)
        elif op=="qall":
            self.register(x[3],owner,depth+len(y))

    def bindings(self,groups,env,owner,guard,coords=()):
        if not groups:
            yield env,guard,coords
            return
        ids,separate,_,e = groups[0]
        domain = self.eval(e,env,owner,guard)
        for xs in product(domain,repeat=len(ids)):
            if separate and len(set(xs))<len(xs): continue
            step = env|{j:{item:1} for j,item in zip(ids,xs)}
            ok = self.c.all(domain[item] for item in xs)
            yield from self.bindings(groups[1:],step,owner,self.c.all((ok,guard)),
                                     coords+tuple(x[0] for x in xs))

    def eval(self,x,env,owner,guard,qualified=False):
        c,p = self.c,self.p
        op,i,a = x[:3]
        if op=="id":
            idx = p["bindings"].get(str(i))
            if idx is not None and idx in env: return env[idx]
            if owner and a=="this": return self.v[owner]
            if owner and a in ("l","r") and not qualified:
                return product_join(c,self.v[owner],self.v[a])
            return self.v[a]
        if op=="num":
            n = int(a[-4:])%16
            return [1 if n&(1<<j) else -1 for j in range(4)]
        if op=="call":
            args = [self.eval(y,env,owner,guard) for y in x[3]]
            if a in p["defs"]:
                _,groups,_,body = p["defs"][a]
                sub = dict(zip((j for group in groups for j in group[0]),args))
                return self.eval(body,sub,"",guard)
            path = self.plus if a in ("desc","childrenOf","ancestorsOf") else self.star
            y = product_join(c,args[0],inverse(path) if a.startswith("ancestors") else path)
            return self.restrict(y,self.edge,True) if a=="subDAG" else y
        if op in OBJECTIVE:
            values = self.eval(x[3],env,owner,guard)
            row = self.terms["source",i,owner]
            row["bits"].extend(c.all((guard,v)) for v in values.values())
            row["limit"]=len(row["bits"])
            return 1 if op=="softno" else c.any(values.values())
        if op=="set" or op.startswith("q"):
            items = []
            # Local binding guard controls truth. The inherited guard affects scores only.
            for sub,ok,key in self.bindings(a,env,owner,1):
                value = self.eval(x[3],sub,owner,c.all((ok,guard)))
                items.append((key,c.any((-ok,value)) if op=="qall" else c.all((ok,value))))
            if op=="set":
                return rel(items)
            return self.quantify(op[1:],[b for _,b in items])
        left = self.eval(a,env,owner,guard)
        if op in QUANTIFIERS: return self.quantify(op,list(left.values()))
        if op=="not": return -left
        if op=="#": return c.count4(left.values())
        if op=="~": return inverse(left)
        if op in ("*","^"):
            z = closure(c,left,self.v["DAGNode"])
            return union(c,z,self.v["iden"]) if op=="*" else z
        right = self.eval(x[3],env,owner,c.all((guard,left)) if op in ("implies","if") else guard,op==".")
        if op=="if":
            neg = self.eval(x[4],env,owner,c.all((guard,-left)))
            if isinstance(right,dict):
                return rel((k,c.select(left,right.get(k,-1),neg.get(k,-1))) for k in sorted(right.keys()|neg.keys()))
            if isinstance(right,list):
                return [c.select(left,u,v) for u,v in zip(right,neg)]
            return c.select(left,right,neg)
        if op=="implies": return c.any((-left,right))
        if op=="and": return c.all((left,right))
        if op=="or": return c.any((left,right))
        if op=="iff": return c.same(left,right)
        if op in ("<:",":>"):
            return self.restrict(left,right,True) if op=="<:" else self.restrict(right,left,False)
        if op in ("->","."):
            return product_join(c,left,right,op==".")
        if op=="+": return union(c,left,right)
        if op in ("&","-"):
            return rel((k,c.all((x,right.get(k,-1)*(1 if op=="&" else -1)))) for k,x in left.items())
        if isinstance(left,list): return c.compare(left,right,op)
        if isinstance(left,dict):
            yes = c.all(c.any((-v,right.get(k,-1))) for k,v in left.items())
            if op in ("=","!="):
                yes = c.all([yes]+[c.any((-v,left.get(k,-1))) for k,v in right.items()])
        else:
            yes = c.same(left,right)
        return -yes if op in ("!=","notin") else yes

    def restrict(self,dom,edges,first):
        return rel((k,self.c.all((v,dom.get((k[0 if first else -1],),-1)))) for k,v in edges.items())

    def quantify(self,op,values):
        if op=="all": return self.c.all(values)
        if op=="some": return self.c.any(values)
        if op=="no": return -self.c.any(values)
        lone = -self.c.at_least(values,2)
        return lone if op=="lone" else self.c.all((lone,self.c.any(values)))

    def measures(self,test):
        components = [[v["priority"],v["direction"],sum(map(test,v["bits"]))] for v in self.terms.values()]
        gains = [sum(map(test,v["bits"]))-v["shift"] for v in self.levels]
        return dict(components=components,gains=gains,objective=[
            v if row["direction"]=="MAX" else -v for v,row in zip(gains,self.levels)],
            directions=[x["direction"] for x in self.levels])

    def restrict_reward(self,s,layer):
        """B08. Expose one bit per actual pair, with no persistent threshold."""
        from .retention import address_checks
        c=self.c
        bits=[]
        for u,v in s["pairs"]:
            src,dst=self.v[u],self.v[v]
            bits.append(c.any(c.all((src.get((i,),-1),dst.get((j,),-1),edge,self.reach.get((i,),-1)))
                              for (i,j),edge in self.edge.items()))
        assumptions=list(bits) if layer["full"] else [c.at_least(bits,layer["t"])]
        cap=layer["cap"]
        if cap is not None:
            assumptions.append(-c.at_least(self.edge.values(),cap+1))
            active=(self.v["DAGNode"][k,] for k in range(self.p["n"],self.scope))
            assumptions.append(-c.at_least(active,layer["maxLive"]+1))
        if layer["equal"]:
            for (i,j),edge in self.edge.items():
                old=c.any(c.all((self.v[u].get((i,),-1),self.v[v].get((j,),-1))) for u,v in s["pairs"])
                assumptions.append(c.any((-edge,c.all((old,self.reach.get((i,),-1))))))
        if layer["equal"] or layer["full"]:
            assumptions.extend(address_checks(s,layer,self,bits))
        return assumptions

    def query_literals(self,q,retention=None):
        assumptions=[]
        cache=vars(self).setdefault('thresholds',{})
        c = self.c
        def at(i,number):
            row = self.levels[i]
            if (i,number) not in cache:
                cache[i,number]=c.at_least(row["bits"],row["shift"]+number)
            return cache[i,number]
        if set(q)!={"kind","m","step","after","incumbent","locks","threshold","layer"} or q["m"]!=self.scope-self.p["n"]:
            raise ValueError("physical query")
        for i,val in enumerate(q["locks"]):
            assumptions.append(c.all((at(i,val),-at(i,val+1))))
        if q["kind"]=="LEVEL":
            assumptions.append(at(len(q["locks"]),q["threshold"]))
        if q["after"] is not None:
            live=(self.v["DAGNode"][j,] for j in range(self.p["n"],self.scope))
            assumptions.append(c.at_least(live,q["after"]+1))
        if q["incumbent"] is not None:
            equal,better = 1,-1
            for i,val in enumerate(q["incumbent"]):
                strict = at(i,val+1)
                better = c.any((better,c.all((equal,strict))))
                equal = c.all((equal,at(i,val),-strict))
            assumptions.append(better)
        if q["layer"] is not None:
            assumptions.extend(self.restrict_reward(retention,q["layer"]))
        c.poll()
        return assumptions


QUANTIFIERS = ("one","lone","some","no")
