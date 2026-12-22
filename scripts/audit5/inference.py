"""P2 proof kernel. Check only submitted instantiations, closures and cliques.
No learner imports. Earlier sequents accumulate within one case only.
"""
from copy import deepcopy
from itertools import combinations
from .source import UNARY as U, BINARY as B, check
from .active import wire


def freeze(x):
    return tuple(map(freeze,x)) if isinstance(x,list) else x


def op(t):
    return t[0] if isinstance(t,tuple) and t and isinstance(t[0],str) else None


def reduce_term(t):
    k=op(t)
    if k=="not":
        arg=t[1]
        a=op(arg)
        if a=="not":return arg[1]
        for x,y in [("no","some"),("in","notin"),("=","!=")]:
            if a in (x,y):
                t=(y if a==x else x,)+arg[1:]
                break
    if op(t) in {"=","!="}:
        for left,right in (t[1:],t[:0:-1]):
            if right=="none":return ("some" if t[0]=="!=" else "no",left)
    if k in {"&","+","and"}:
        stack=[t]
        while stack:
            node=stack.pop()
            if op(node)=="reward":return t
            if isinstance(node,tuple):stack.extend(node)
        parts=sorted(flatten(t,k),key=repr)
        value=parts[0]
        for item in parts[1:]:value=(k,value,item)
        return value
    if op(t)==".":
        _,a,b=t
        if isinstance(a,str) and b in ("l","r"):
            return a+"."+b
        if op(b) in {"*","^"} and b[1] in (("+","l","r"),("+","r","l")):
            return ("self" if b[0]=="*" else "strict",a)
    return t


def substitute(t,env):
    if isinstance(t,str):
        stem,sep,suffix=t.partition(".")
        return env.get(stem,stem)+sep+suffix
    if isinstance(t,tuple): return reduce_term(tuple(substitute(v,env) for v in t))
    return t


def roots(p,proof=None):
    from itertools import count
    virtual=count(-1,-1)
    ancestors=[]
    def expr(t,env,owner,rhs=False):
        k,i=t[:2]
        if k=="id":
            ref=p["bindings"].get(str(i))
            if ref is not None: return env.get(ref,"?"+str(ref))
            if t[2]=="this": return owner
            if owner and not rhs and t[2] in ("l","r"): return owner+"."+t[2]
            return t[2]
        if k=="num": return ("num",int(t[2][-4:])%16)
        if k=="call":
            fn=t[2]
            args=[expr(y,env,owner) for y in t[3]]
            if fn in p["defs"]:
                _,params,_,body=p["defs"][fn]
                ids=[i for g in params for i in g[0]]
                ancestors.append(i)
                result=expr(body,dict(zip(ids,args,strict=True)),"")
                ancestors.pop()
                return result
            if fn in ("childrenOf","desc"): return ("strict",args[0])
            if fn in ("childrenAndSelfOf","subNodes"): return ("self",args[0])
            return ("builtin",fn,*args)
        if k.startswith("q") or k=="set":
            sub=dict(env)
            decls=[]
            for ids,dis,_,d in t[2]:
                domain=expr(d,sub,owner)
                bound=tuple(next(virtual) if ancestors else j for j in ids)
                sub.update({a:"?"+str(b) for a,b in zip(ids,bound)})
                decls.append((bound,dis,domain))
            return (k,tuple(decls),expr(t[3],sub,owner))
        if k in ("minsome","softno","maxsome"): return ("reward",i)
        original=(k,*(expr(t[j],env,owner,k=="." and j==3) for j in range(2,len(t))))
        reduced=reduce_term(original)
        if proof is not None and original!=reduced:
            proof.append([token,actor,ancestors[:],i,p["spans"][i],"R01/"+k,original,reduced])
        return reduced
    seq=[]
    for token,r,actor,x in p["facts"]:
        if r is None:seq.append((token,actor,expr(x,{},actor)))
    return seq


def flatten(x,k):
    if op(x)==k: return flatten(x[1],k)+flatten(x[2],k)
    return [x]


def parts(t):
    if op(t)=="=" and "none" in t[1:]:
        return t[2] if t[1]=="none" else t[1]
    if op(t)=="no": return t[1]


def split(t):
    if op(t) in ("in","="):
        return [t[1:],t[:0:-1]] if t[0]=="=" else [t[1:]]
    return []


def test(k,a,b):
    return {"<":a<b,">":a>b,"=":a==b,"!=":a!=b,"<=":a<=b,">=":a>=b}[k]


def intervals(p,a,H):
    n=p["n"]
    C=a["effective"]-n
    result={}
    for k in [*p["ops"],"DAGNode","Literal","@edge"]:
        lo,hi=(1,2*C) if k=="@edge" else (a["signatures"][k]["mandatory"],a["signatures"][k]["cap"])
        if k in p["ops"]: hi=min(hi,C)
        ok=set(range(-8,8))
        def named(t):
            return t==k if k!="@edge" else t in (("+","l","r"),("+","r","l"))
        for t in H:
            rel=op(t)
            if rel in ("no","some","lone","one") and named(t[1]):
                if rel in ("some","one"): lo=max(lo,1)
                if rel!="some": hi=min(hi,int(rel!="no"))
            if named(parts(t)): hi=0
            if rel=="=" and any(named(x) and y=="root" for x,y in split(t)):
                lo,hi=max(lo,1),min(hi,1)
            if rel in ("=","!=","<",">","<=",">="):
                for x,y,left in [(t[1],t[2],True),(t[2],t[1],False)]:
                    if op(x)=="#" and named(x[1]) and op(y)=="num":
                        v=y[1] if y[1]<8 else y[1]-16
                        ok={r for r in ok if (test(rel,r,v) if left else test(rel,v,r))}
        starts=[lo+(r-lo)%16 for r in ok if lo+(r-lo)%16<=hi]
        ends=[hi-(hi-r)%16 for r in ok if hi-(hi-r)%16>=lo]
        result[k]=[min(starts),max(ends)] if starts else [1,0]
    return result


def pair(x,y):
    return tuple(sorted((x,y)))


class Context:
    def __init__(self,p,a,source):
        self.p,self.a=p,a
        self.types=frozenset([*p["ops"],"Literal"])
        self.aps={f"x{i}" for i in range(p["n"])}
        self.named=self.aps|a["types"].keys()
        self.live=self.named|{"root"}
        self.empty=set()
        self.labels={x:{a["types"].get(x,"Literal")} for x in self.named}
        self.eq={pair(x,y) for x,y in a["aliases"].items() if x!=y}
        self.neq=set()
        self.less=set()
        self.reach={"root"}
        self.diff=set()
        self.hard=set()
        self.branches=set()
        self.fresh=set()
        for _,_,t in source: self.add(t)
        self.bounds=intervals(p,a,self.hard)

    def add(self,t):
        self.hard.update(flatten(t,"and"))
        self.bounds=intervals(self.p,self.a,self.hard)

    def path(self,x):
        if not isinstance(x,str): return False
        name,*ports=x.split(".")
        return (name in self.named|self.fresh|{"root"} and all(i in ("l","r") for i in ports))

    def dom(self,x):
        if self.path(x): return self.labels.get(x,self.types)
        if x in self.types: return {x}
        if x=="none": return set()
        if op(x) in ("&","+"):
            a,b=map(self.dom,x[1:])
            return a|b if op(x)=="+" else a&b
        return self.types

    def same(self,x,y):
        return x==y or pair(x,y) in self.eq

    def apart(self,x,y):
        return pair(x,y) in self.neq

    def member(self,x,t):
        if x not in self.live: return False
        if t=="DAGNode": return True
        if self.path(t): return t in self.live and self.same(x,t)
        if op(t) in ("strict","self"):
            u=t[1]
            return ((u,x) in self.less or t[0]=="self" and
                    (self.path(u) and self.same(x,u) or u=="root" and x in self.reach))
        if t in self.types: return self.dom(x)<={t}
        if op(t)=="&": return all(self.member(x,y) for y in t[1:])
        if op(t)=="+": return any(self.member(x,y) for y in t[1:])
        return ("in",x,t) in self.hard

    def guard(self,t):
        if t in self.hard or t=="true": return True
        if op(t)=="in": return self.member(t[1],t[2])
        if op(t)=="some":
            return any(self.member(x,t[1]) for x in self.live) or self.bounds.get(t[1],[0])[0]>0
        if op(t) in ("=","!=") and all(x in self.live for x in t[1:]):
            return (self.same if t[0]=="=" else self.apart)(*t[1:])
        if op(t)=="and": return all(map(self.guard,t[1:]))
        if op(t)=="or": return any(map(self.guard,t[1:]))
        return False

    def check_trigger(self,t,ids,serial):
        check(t in self.hard,"missing source sequent")
        if op(t)=="implies":
            check(not ids and self.guard(t[1]),"unproved guard")
            self.add(t[2])
            return
        check(op(t) in ("qall","qsome","qone"),"invalid trigger")
        env={}
        for names,disj,d in t[1]:
            domain=substitute(d,env)
            values=[]
            for i in names:
                x=ids[str(i)]
                if t[0]=="qall":
                    check(self.member(x,domain),"unproved membership")
                    if disj: check(all(self.apart(x,y) for y in values),"unproved disj")
                else:
                    check(x=="$"+str(serial)+"_"+str(i) and x not in self.fresh,"witness escape")
                    self.fresh.add(x)
                    self.live.add(x)
                    self.add(("in",x,domain))
                    if disj: self.neq.update(pair(x,y) for y in values)
                values.append(x)
                env["?"+str(i)]=x
        check(len(env)==len(ids),"unused substitution")
        self.add(substitute(t[2],env))

    def separated(self,x):
        for t in self.hard:
            terms=flatten(parts(t),"&")
            if sorted(terms,key=str)==["l","r"]: return True
            for tag in ("self",None):
                needed=[x+".l",x+".r"]
                if tag: needed=[(tag,v) for v in needed]
                if all(y in terms for y in needed) and all(
                      y in needed or tag and y in ("Literal","DAGNode") for y in terms):
                    return True
        return False

    def prove(self,c):
        rule,x,*rest=c
        check(self.path(x),"path identity")
        origin,_,role=x.rpartition(".")
        live=x in self.live
        links=[kv for t in self.hard for kv in split(t)]
        if rule=="T":
            allowed=set(rest[0])
            check(list(rest[0])==sorted(allowed) and allowed<self.dom(x),"no label refinement")
            labels=set(self.dom(x))
            for u,v in links:
                if u==x: labels.intersection_update(self.dom(v))
            for z in self.live:
                if self.same(z,x): labels.intersection_update(self.dom(z))
            for r,required in (("l",U|B),("r",B)):
                if x+"."+r in self.live: labels.intersection_update(required)
                if x+"."+r in self.empty: labels-=required
            for z in self.types:
                if self.bounds[z][1]==0: labels.discard(z)
            check(labels<=allowed,"unjustified type refinement")
            self.labels[x]=allowed
        elif rule=="live":
            check((origin in self.live and self.dom(origin)<=(B if role=="r" else U|B))
                  or any(z.startswith(x+".") for z in self.live)
                  or any(op(t) in ("one","some") and t[1]==x for t in self.hard)
                  or any(v==x and (u in self.live or self.bounds.get(u,[0])[0]>0)
                         for u,v in links),"unproved existence")
            self.live.add(x)
        elif rule=="dead":
            check(not self.dom(x) or origin in self.empty or
                  origin and not self.dom(origin)&(B if role=="r" else U|B)
                  or any(parts(t)==x for t in self.hard)
                  or any(u==x and v in self.empty for u,v in links),"unproved absence")
            self.empty.add(x)
        elif rule=="A":
            check(live and (any(self.same(x,v) for v in self.reach)
                  or any(v in self.reach and y==x for v,y in self.less)
                  or any(y==x and op(t) in ("self","strict") and t[1] in self.reach
                         for y,t in links)),"unproved reach")
            self.reach.add(x)
        elif rule=="D":
            check(live and self.dom(x)<=B and (self.separated(x) or
                  self.apart(x+".l",x+".r")),"invalid local separation")
            self.diff.add(x)
        else:
            y,=rest
            check(live and y in self.live,"missing live endpoints")
            if rule=="eq":
                a,_,b=y.rpartition(".")
                check(self.same(x,y) or (x,y) in links or (y,x) in links
                      or (role and b==role and self.same(origin,a))
                      or any(self.same(x,z) and self.same(y,z) for z in self.live)
                      or any(hi==1 and z in self.types and self.dom(x)|self.dom(y)<={z}
                             for z,(lo,hi) in self.bounds.items()),"unjustified merge")
                self.eq.add(pair(x,y))
            elif rule=="lt":
                check(y.rpartition(".")[0]==x or
                      any((self.same(x,u) and self.same(v,y)) or
                          (u==x and (v,y) in self.less) for u,v in self.less)
                      or any(t==y and v==("strict",x) for t,v in links),"strict ancestor")
                self.less.add((x,y))
            elif rule=="neq":
                aliases=self.a["aliases"]
                check(x in self.named and y in self.named and aliases.get(x,x)!=aliases.get(y,y)
                      or not self.dom(x)&self.dom(y) or (x,y) in self.less or (y,x) in self.less
                      or any(self.same(x,u) and self.same(y,v) or self.same(x,v) and self.same(y,u)
                             for u,v in self.neq)
                      or any((rel,u,v) in self.hard for u,v in [(x,y),(y,x)]
                             for rel in ("!=","notin"))
                      or any({x,y}=={z+".l",z+".r"} for z in self.diff),"unproved inequality")
                self.neq.add(pair(x,y))
            else: check(False,"unknown proof operation")

    def external(self):
        claims=set()
        for x in self.live:
            if x.startswith("$"): continue
            claims.add("live "+x)
            if x in self.reach: claims.add("reach "+x)
            if x in self.diff: claims.add("distinct "+x)
            for label in self.types-self.dom(x): claims.add("excludes "+x+" "+label)
        for key,relation in (("same",self.eq),("apart",self.neq),("lt",self.less)):
            claims.update(" ".join((key,x,y)) for x,y in relation if not x.startswith("$") and not y.startswith("$"))
        return sorted(claims)

    def finish(self,groups):
        cats=dict(U=U,B=B,M=B|U,L={"Literal"},D=B)
        cats.update({"/"+z:{z} for z in self.types})
        check(set(groups)==set(cats),"witness categories")
        for k,g in groups.items():
            for v in g:
                check(v in self.live and self.dom(v)<=cats[k],"clique membership")
                if k=="D": check(v in self.diff,"different children")
                if k=="L": check(v in self.reach,"unreachable literal")
            for x,y in combinations(g,2):
                check(x!=y and self.apart(x,y) and not self.same(x,y),"clique pair")
        lo={z:max(len(groups["/"+z]),self.bounds[z][0]) for z in self.types}
        lim={z:self.bounds[z][1] for z in self.types}
        L=max(1,len(groups["L"]))
        D=max(L-1,len(groups["D"]))
        unary=max(len(groups["U"]),sum(lo[z] for z in U&self.types))
        binary=max(D,len(groups["B"]),sum(lo[z] for z in B&self.types))
        if any(parts(t) in (("&","l","r"),("&","r","l")) for t in self.hard): D=binary
        m=max(1,len(groups["M"]),unary+binary,self.bounds["DAGNode"][0]-self.p["n"])
        edge=max(m+D,self.bounds["@edge"][0])
        cap=self.bounds["DAGNode"][1]-self.p["n"]
        bad=(self.a["impossible"] or "false" in self.hard or bool(self.empty & self.live)
             or any(self.same(x,y) for x,y in self.neq|self.less)
             or any(not self.dom(x) for x in self.live)
             or any(a>b for a,b in self.bounds.values())
             or m>cap or edge>self.bounds["@edge"][1] or edge>2*cap
             or any(lo[z]>lim[z] for z in self.types)
             or any(count>sum(lim[z] for z in self.types&cat)
                    for count,cat in [(unary,U),(binary,B),(m,U|B)]))
        return dict(L=L,D=D,U=unary,B=binary,M=m,E=edge,labels=lo,conflict=bad,common=self.external())


def replay(p,a,proof,same):
    rows=proof["facts"]
    rewrites=[]
    src=roots(p,rewrites)
    for j,entry in enumerate(rewrites):
        same(proof["rewrites"][j],wire(entry),"R01 local rewrite "+str(j))
    check(len(proof["rewrites"])==len(rewrites),"extra R01 rewrite")
    spans=[[i,p["spans"][i],owner] for i,owner,t in src]
    cursor=0
    def consume(rule,guard,prior,claim,ids=None,classes=None):
        nonlocal cursor
        j=cursor
        cursor+=1
        same(rows[j],wire(dict(id=j,rule=rule,guard=guard,scope=a["request"],region="global",
             sourceSpan=spans if j==0 else 0,bindingIds=ids or {},premises=prior,conclusion=claim,
             witnessClasses=classes or {})),"proof node "+str(j))
        return j
    consume("R01",[],[],src,p["bindings"],a["aliases"])
    def branch(ctx,guard,parent):
        while True:
            node=rows[cursor]
            k=node["rule"]
            c=freeze(node["conclusion"])
            if k=="R07":
                check(c in ctx.hard and op(c) in {"or","if"},"case origin")
                start=consume(k,guard,[parent],c)
                arms=[]
                ends=[]
                for i,t in enumerate(c[-2:]):
                    child=deepcopy(ctx)
                    child.add(t)
                    if c[0]=="if" and i==0: child.add(c[1])
                    j,result=branch(child,guard+[[start,i]],start)
                    ends.append(j)
                    if not result["conflict"]: arms.append(result)
                if not arms: ans={"conflict":True}
                else:
                    ans={z:min(v[z] for v in arms) for z in ("M","D","E","L","U","B")}
                    ans["common"]=sorted(set.intersection(*(set(arm["common"]) for arm in arms)))
                    ans.update(labels={z:min(v["labels"][z] for v in arms) for z in ctx.types},conflict=False)
                return consume("meet",guard,ends,ans),ans
            if k=="R09-R10":
                classes=node["witnessClasses"]
                ans=ctx.finish(classes)
                return consume(k,guard,[parent],dict(ranges=ctx.bounds,bounds=ans),classes=classes),ans
            if k=="R06":
                ids=node["bindingIds"]
                ctx.check_trigger(c,ids,cursor)
                parent=consume(k,guard,[parent],c,ids)
            elif k=="R02":
                check(c in ctx.types and ctx.bounds[c][0]>0,"absent type")
                x="$"+str(cursor)
                ctx.fresh.add(x)
                ctx.live.add(x)
                ctx.labels[x]={c}
                parent=consume(k,guard,[parent],c,classes={x:c})
            else:
                expected={"live":"exist","dead":"absent","T":"arity","A":"reach","D":"ports",
                          "eq":"merge","lt":"ancestor","neq":"apart"}[c[0]]
                ctx.prove(c)
                parent=consume(expected,guard,[parent],c,classes=list(c[1:2] if c[0]=="T" else c[1:]))
    j,bd=branch(Context(p,a,src),[],0)
    check(cursor==len(rows),"unused proof")
    check(all(type(s) is str for s in proof["unknown"]),"unknown reasons")
    same(proof,wire(dict(rewrites=rewrites,facts=rows,root=j,unknown=proof["unknown"],**bd)),"bound root")
    return dict(rewrites=rewrites,facts=rows,root=j,unknown=proof["unknown"],**bd)
