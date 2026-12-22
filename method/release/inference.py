"""Guarded source judgements, independent of allocation of physical slots.

The proof is a chain of sequents (previous state AND new conclusion), with
two scoped subderivations for a fork. No negative solver decisions enter it.
"""
from copy import deepcopy
from itertools import combinations, product
import operator
from .frontend import UNARY, BINARY, OBJECTIVE

U,B=set(UNARY),set(BINARY)
COMPARE={"=":operator.eq,"!=":operator.ne,"<":operator.lt,">":operator.gt,
         "<=":operator.le,">=":operator.ge}


def tag(x):
    return x[0] if type(x) is tuple and x and type(x[0]) is str else ""


def pure(x):
    return type(x) is not tuple or (tag(x)!="reward" and all(map(pure,x)))


def make(seq):
    """Orient only typed local equivalences. Never write back to the source AST."""
    k=tag(seq)
    if k=="not":
        x=seq[1]
        if tag(x)=="not": return x[1]
        dual={"some":"no","no":"some","=":"!=","!=":"=","in":"notin","notin":"in"}
        if tag(x) in dual: seq=(dual[x[0]],*x[1:])
    if tag(seq) in ("=","!=") and "none" in seq[1:]:
        return ("no" if seq[0]=="=" else "some",seq[2] if seq[1]=="none" else seq[1])
    if k in ("and","&","+") and (k!="and" or pure(seq)):
        first,*rest=sorted(factors(seq,k),key=repr)
        for x in rest: first=(k,first,x)
        return first
    if tag(seq)==".":
        _,base,step=seq
        if type(base) is str and step in ("l","r"): return base+"."+step
        if tag(step) in ("^","*") and step[1] in (("+","r","l"),("+","l","r")):
            return ("strict" if step[0]=="^" else "self",base)
    return seq


def ground(t,names):
    if type(t) is tuple: return make(tuple(ground(v,names) for v in t))
    if type(t) is str and t.startswith("?"):
        root,sep,ports=t.partition(".")
        return names.get(root,root)+sep+ports
    return t


def normalize(p,log=None):
    fresh=0
    calls=[]
    def local(seq,i):
        result=make(seq)
        if result!=seq and log is not None:
            log.append([fact,who,list(calls),i,p["spans"][i],"R01/"+seq[0],seq,result])
        return result
    def walk(x,env,owner,field=False):
        k,i,z=x[:3]
        if k=="id":
            j=p["bindings"].get(str(i))
            if j is not None: return env.get(j,"?"+str(j))
            if z=="this": return owner
            if z in ("l","r") and owner and not field: return owner+"."+z
            return z
        if k=="num": return ("num",int(z[-4:])&15)
        if k in OBJECTIVE: return ("reward",i)
        if k=="call":
            args=[walk(v,env,owner) for v in x[3]]
            if z in p["defs"]:
                _,params,_,body=p["defs"][z]
                calls.append(i)
                value=walk(body,dict(zip([j for ids,*_ in params for j in ids],args,strict=True)),"")
                calls.pop()
                return value
            if z in ("subNodes","childrenAndSelfOf"): return ("self",*args)
            if z in ("desc","childrenOf"): return ("strict",*args)
            return ("builtin",z,*args)
        if k=="set" or k.startswith("q"):
            nonlocal fresh
            env=env.copy()
            groups=[]
            for ns,d,_,t in z:
                dom=walk(t,env,owner)
                ids=[]
                for j in ns:
                    if calls:
                        fresh-=1
                        env[j]="?"+str(fresh)
                    ids.append(fresh if calls else j)
                groups.append((tuple(ids),d,dom))
            return k,tuple(groups),walk(x[3],env,owner)
        return local((k,*(walk(y,env,owner,k=="." and pos==1) for pos,y in enumerate(x[2:]))),i)
    src=[]
    for fact,rank,who,x in p["facts"]:
        if rank is None: src.append((fact,who,walk(x,{},who)))
    return src


def refine(lo,hi,residues):
    first=[lo+(i-lo)%16 for i in residues]
    last=[hi-(hi-i)%16 for i in residues]
    if not first or min(first)>hi: return [1,0]
    return [min(first),max(last)]


def count_bounds(p,a,atoms):
    n=p["n"]
    C=a["effective"]-n
    def key(x):
        if x in (("+","l","r"),("+","r","l")): return "@edge"
        return x
    ranges={k:[a["signatures"][k]["mandatory"],min(a["signatures"][k]["cap"],C)]
            for k in p["ops"]}
    ranges.update(Literal=[n,n],DAGNode=[a["signatures"]["DAGNode"]["mandatory"],n+C],**{"@edge":[1,2*C]})
    allowed={k:set(range(16)) for k in ranges}
    def signed(x): return (x+8)%16-8
    for t in atoms:
        k=tag(t)
        if k in ("no","one","lone","some"):
            name=key(t[1])
            if name in ranges:
                row=ranges[name]
                if k in ("one","some"): row[0]=max(row[0],1)
                if k!="some": row[1]=min(row[1],int(k!="no"))
        if k not in COMPARE: continue
        for rev in (False,True):
            x,y=t[1+rev],t[2-rev]
            if k=="=" and key(x) in ranges:
                row=ranges[key(x)]
                if y=="none": row[1]=0
                if y=="root": row[:]=max(row[0],1),min(row[1],1)
            if tag(x)=="#" and tag(y)=="num" and key(x[1]) in allowed:
                val=signed(y[1])
                ok=allowed[key(x[1])]
                ok.intersection_update(i for i in range(16) if COMPARE[k](
                    *((val,signed(i)) if rev else (signed(i),val))))
    return {k:refine(*pair,allowed[k]) for k,pair in ranges.items()}


def factors(x,kind):
    if tag(x)==kind: return factors(x[1],kind)+factors(x[2],kind)
    return [x]


class World:
    def __init__(self,p,a,src):
        self.names={f"x{i}":"Literal" for i in range(p["n"])}|a["types"]
        self.live=set(self.names)|{"root"}
        self.labels={v:{lab} for v,lab in self.names.items()}
        self.default={"Literal",*p["ops"]}
        self.paths=set(self.live)
        self.stems=set(self.live)
        self.dead=set()
        self.aliases={tuple(sorted((x,y))) for x,y in a["aliases"].items() if x!=y}
        self.diff=set()
        self.order=set()
        self.reached={"root"}
        self.separate=set()
        self.opened=set()
        self.done=set()
        self.atoms={}
        self.guard=[]
        self.parent=0
        for _,_,x in src: self.add(x)

    def add(self,x):
        for t in factors(x,"and"):
            self.atoms[t]=None
            def scan(y):
                if type(y) is tuple:
                    for z in y: scan(z)
                elif type(y) is str and y.split(".")[0] in self.stems:
                    while y and y not in self.paths:
                        self.paths.add(y)
                        y=y.rpartition(".")[0]
            scan(t)

    def allowed(self,t):
        if t in self.paths: return self.labels.get(t,self.default)
        if t in self.default: return {t}
        if t=="none": return set()
        if tag(t)=="&": return self.allowed(t[1])&self.allowed(t[2])
        if tag(t)=="+": return self.allowed(t[1])|self.allowed(t[2])
        return self.default

    def same(self,x,y):
        return x==y or tuple(sorted((x,y))) in self.aliases

    def apart(self,x,y):
        return tuple(sorted((x,y))) in self.diff

    def contains(self,x,t):
        if x not in self.live: return False
        if t in self.paths: return t in self.live and self.same(x,t)
        if t in self.default: return self.allowed(x)<={t}
        if t=="DAGNode": return True
        if tag(t) in ("strict","self"):
            start=t[1]
            return (start,x) in self.order or t[0]=="self" and (
                start in self.live and self.same(x,start) or start=="root" and x in self.reached)
        if tag(t) in ("&","+"):
            return (all if t[0]=="&" else any)(self.contains(x,s) for s in t[1:])
        return ("in",x,t) in self.atoms

    def entails(self,t):
        if t in self.atoms or t=="true": return True
        k=tag(t)
        if k=="some":
            return self.ranges.get(t[1],[0])[0]>0 or any(self.contains(x,t[1]) for x in self.live)
        if k=="in": return self.contains(*t[1:])
        if k in ("=","!=") and set(t[1:])<=self.live:
            return (self.same if k=="=" else self.apart)(*t[1:])
        if k in ("and","or"): return (all if k=="and" else any)(map(self.entails,t[1:]))
        return False


class Analysis:
    def __init__(self,p,a,checkpoint):
        self.p,self.a,self.check=p,a,checkpoint
        self.nodes=[]
        self.notes=set()
        self.forks=0
        self.instances=0
        self.attempts=0
        self.exhausted=False

    def emit(self,w,rule,c,ids=None,classes=None,parents=None,spans=0):
        j=len(self.nodes)
        if self.check and j%256==0: self.check()
        self.nodes.append(dict(id=j,rule=rule,scope=self.a["request"],region="global",premises=parents
             if parents is not None else [w.parent],conclusion=c,guard=w.guard,
             bindingIds=ids or {},sourceSpan=spans,witnessClasses=classes or {}))
        w.parent=j
        return j

    def step(self,w,rule,action,*args):
        self.emit(w,rule,[action,*args],classes=list(args[:1] if action=="T" else args))

    def setup(self,w):
        w.ranges=count_bounds(self.p,self.a,w.atoms)
        w.forbid=set()
        w.force=set()
        w.links=[]
        w.sep=set()
        w.global_sep=False
        for t in w.atoms:
            op=tag(t)
            if op in ("=","in"):
                w.links.append(t[1:])
                if op=="=": w.links.append((t[2],t[1]))
            if op in ("one","some"): w.force.add(t[1])
            if op=="no": v=t[1]
            elif op=="=" and "none" in t[1:]: v=t[1] if t[2]=="none" else t[2]
            else: continue
            w.forbid.add(v)
            bits=factors(v,"&")
            if len(bits)==2 and set(bits)=={"l","r"}: w.global_sep=True
            for kind in ("self","port"):
                operands=[z for z in bits if kind!="self" or z not in ("Literal","DAGNode")]
                if kind=="self":
                    if not all(tag(z)=="self" for z in operands): continue
                    operands=[z[1] for z in operands]
                if not operands or not all(type(z) is str for z in operands): continue
                root=operands[0].rpartition(".")[0]
                if root in w.paths and set(operands)=={root+".l",root+".r"}: w.sep.add(root)
        for name in sorted(w.default):
            if w.ranges[name][0] and not any(w.allowed(x)<={name} for x in w.live):
                point="$"+str(len(self.nodes))
                self.emit(w,"R02",name,classes={point:name})
                w.stems.add(point)
                w.paths.add(point)
                w.labels[point]={name}
                w.live.add(point)

    def saturate(self,w):
        self.setup(w)
        aliases=self.a["aliases"]
        def distinct(x,y):
            if not w.apart(x,y):
                w.diff.add(tuple(sorted((x,y))))
                self.step(w,"apart","neq",x,y)
        def edge(x,y):
            if (x,y) not in w.order:
                w.order.add((x,y))
                self.step(w,"ancestor","lt",x,y)
        while True:
            size=len(self.nodes)
            live=w.live
            def merge(x,y):
                if not w.same(x,y):
                    w.aliases.add(tuple(sorted((x,y))))
                    self.step(w,"merge","eq",x,y)
            for x in sorted(w.paths,key=lambda x:(len(x),x)):
                parent,_,r=x.rpartition(".")
                needs=B if r=="r" else U|B
                if x not in live and (x in w.force or
                      parent in live and w.allowed(parent)<=needs or
                      any(z.startswith(x+".") for z in live) or
                      any(v==x and (u in live or w.ranges.get(u,[0])[0]) for u,v in w.links)):
                    live.add(x)
                    self.step(w,"exist","live",x)
                types=set(w.allowed(x))
                types-={z for z in w.default if w.ranges[z][1]==0}
                for u,v in w.links:
                    if u==x: types.intersection_update(w.allowed(v))
                for u in live:
                    if w.same(x,u): types.intersection_update(w.allowed(u))
                for role,required in ((".l",U|B),(".r",B)):
                    if x+role in live: types.intersection_update(required)
                    if x+role in w.dead: types-=required
                if types!=w.allowed(x):
                    w.labels[x]=types
                    self.step(w,"arity","T",x,sorted(types))
                if x not in w.dead and (not types or x in w.forbid or
                      parent in w.dead or parent and not w.allowed(parent)&needs or
                      any(x==u and v in w.dead for u,v in w.links)):
                    w.dead.add(x)
                    self.step(w,"absent","dead",x)
                if x in live and parent in live: edge(parent,x)
            for x,t in w.links:
                if x not in live: continue
                if t in live: merge(x,t)
                if tag(t)=="strict" and t[1] in live: edge(t[1],x)
            members=sorted(live)
            groups={x:{x} for x in members}
            for x,y in w.aliases:
                groups[x].add(y)
                groups[y].add(x)
            for x,y in combinations(members,2):
                p,_,u=x.rpartition(".")
                q,_,v=y.rpartition(".")
                common=w.allowed(x)|w.allowed(y)
                if (groups[x]&groups[y] or u and u==v and w.same(p,q) or
                    len(common)==1 and w.ranges[next(iter(common))][1]==1):
                    merge(x,y)
                if (x in w.names and y in w.names and aliases.get(x,x)!=aliases.get(y,y)
                    or not w.allowed(x)&w.allowed(y) or (x,y) in w.order or (y,x) in w.order
                    or any((k,i,j) in w.atoms for i,j in ((x,y),(y,x)) for k in ("!=","notin"))):
                    distinct(x,y)
            successors={x:set() for x in members}
            for x,y in w.order: successors[x].add(y)
            for x,y in sorted(w.order):
                for z in sorted(successors[y]): edge(x,z)
                for i in sorted(groups[x]):
                    for j in sorted(groups[y]): edge(i,j)
            for x,y in sorted(w.diff):
                for i in sorted(groups[x]):
                    for j in sorted(groups[y]): distinct(i,j)
            for x in members:
                if x not in w.reached and (groups[x]&w.reached or any((y,x) in w.order for y in w.reached)
                    or any(u==x and tag(t) in ("self","strict") and t[1] in w.reached for u,t in w.links)):
                    w.reached.add(x)
                    self.step(w,"reach","A",x)
                l,r=x+".l",x+".r"
                if x not in w.separate and w.allowed(x)<=B and (w.apart(l,r) or w.global_sep or x in w.sep):
                    w.separate.add(x)
                    self.step(w,"ports","D",x)
                if x in w.separate and l in live and r in live: distinct(l,r)
            if size==len(self.nodes): break
            if len(self.nodes)>65000:
                self.notes.add("finite closure budget")
                self.exhausted=True
                break

    def activate(self,w):
        changed=False
        for t in list(w.atoms):
            k=tag(t)
            if k=="implies":
                if t not in w.done and w.entails(t[1]):
                    w.done.add(t)
                    self.emit(w,"R06",t)
                    w.add(t[2])
                    changed=True
                elif t not in w.done: self.notes.add("antecedent not yet established")
                continue
            if k not in {"qall","qsome","qone"}:
                if k not in {"some","one","no","lone","=","in","!=","notin","or","if",*COMPARE}:
                    self.notes.add("no hard rule for "+k)
                continue
            if k!="qall" and t in w.done: continue
            decls=t[1]
            keys=[j for ids,_,d in decls for j in ids]
            choices=product(sorted(w.live),repeat=len(keys)) if k=="qall" else [
                ["$"+str(len(self.nodes))+"_"+str(j) for j in keys]]
            for values in choices:
                self.attempts+=1
                if self.attempts>24000 or self.instances>=192:
                    self.notes.add("finite binder work limit")
                    self.exhausted=True
                    return changed
                env={"?"+str(j):x for j,x in zip(keys,values)}
                if (t,tuple(values)) in w.done: continue
                valid=True
                for ids,disj,term in decls:
                    xs=[env["?"+str(j)] for j in ids]
                    dom=ground(term,env)
                    if k=="qall":
                        if not all(w.contains(x,dom) for x in xs) or (
                            disj and not all(w.apart(x,y) for x,y in combinations(xs,2))):
                            valid=False
                            break
                    else:
                        for x in xs:
                            w.live.add(x)
                            w.stems.add(x)
                            w.paths.add(x)
                            w.add(("in",x,dom))
                        if disj: w.diff.update(tuple(sorted(z)) for z in combinations(xs,2))
                if not valid: continue
                self.emit(w,"R06",t,ids={str(j):x for j,x in zip(keys,values)})
                w.done.add((t,tuple(values)))
                if k!="qall": w.done.add(t)
                w.add(ground(t[2],env))
                changed=True
                self.instances+=1
        return changed

    def conclude(self,w):
        def clique(allowed,vertices):
            found=[]
            for x in sorted(vertices):
                if w.allowed(x)<=allowed and all(w.apart(x,y) and not w.same(x,y) for y in found):
                    found.append(x)
            return found
        groups={k:clique(allowed,w.live) for k,allowed in [("U",U),("B",B),("M",B|U)]}
        groups["D"]=clique(B,w.separate)
        groups["L"]=clique({"Literal"},w.reached)
        counts={}
        for op in sorted(w.default):
            found=groups["/"+op]=clique({op},w.live)
            counts[op]=max(len(found),w.ranges[op][0])
        def total(ops): return sum(counts.get(x,0) for x in ops)
        def maximum(ops): return sum(w.ranges[x][1] for x in ops&w.default)
        L=max(1,len(groups["L"]))
        D=max(L-1,len(groups["D"]))
        u=max(len(groups["U"]),total(U))
        b=max(D,len(groups["B"]),total(B))
        if w.global_sep: D=b
        n=self.p["n"]
        cap=w.ranges["DAGNode"][1]-n
        m=max(1,u+b,len(groups["M"]),w.ranges["DAGNode"][0]-n)
        cost=max(m+D,w.ranges["@edge"][0])
        bad=(self.a["impossible"] or "false" in w.atoms or bool(w.dead&w.live)
            or any(not w.allowed(z) for z in w.live)
            or any(w.same(x,y) for x,y in w.order|w.diff)
            or any(x>y for x,y in w.ranges.values())
            or any(v>w.ranges[k][1] for k,v in counts.items())
            or m>min(cap,maximum(U|B)) or cost>min(2*cap,w.ranges["@edge"][1])
            or u>maximum(U) or b>maximum(B))
        # Branch-local Skolem points never enter the common external vocabulary.
        common=[]
        for x in w.live:
            if x.startswith("$"): continue
            common.append("live "+x)
            if x in w.reached: common.append("reach "+x)
            if x in w.separate: common.append("distinct "+x)
            common.extend(f"excludes {x} {z}" for z in w.default-w.allowed(x))
        for relation,label in [(w.aliases,"same"),(w.diff,"apart"),(w.order,"lt")]:
            common.extend(f"{label} {x} {y}" for x,y in relation if "$" not in x+y)
        return dict(L=L,U=u,B=b,D=D,M=m,E=cost,labels=counts,conflict=bad,common=sorted(common)),groups

    def branch(self,w):
        while True:
            self.saturate(w)
            ans,classes=self.conclude(w)
            if ans["conflict"] or self.exhausted: break
            if self.activate(w): continue
            t=next((x for x in w.atoms if tag(x) in {"or","if"} and x not in w.opened),None)
            if t is None: break
            if self.forks>=24:
                self.notes.add("case budget, uncovered choices weakened")
                break
            self.forks+=1
            fork=self.emit(w,"R07",t)
            w.opened.add(t)
            ends=[]
            arms=[]
            for i,part in enumerate(t[-2:]):
                u=deepcopy(w)
                u.guard=w.guard+[[fork,i]]
                if tag(t)=="if" and not i: u.add(t[1])
                u.add(part)
                v=self.branch(u)
                ends.append(u.parent)
                if not v["conflict"]: arms.append(v)
            ans=dict(conflict=not arms)
            if arms:
                for k in "LUBDME": ans[k]=min(v[k] for v in arms)
                ans["common"]=[x for x in arms[0]["common"] if all(x in v["common"] for v in arms)]
                ans["labels"]={k:min(v["labels"][k] for v in arms) for k in sorted(w.default)}
            self.emit(w,"meet",ans,parents=ends)
            return ans
        self.emit(w,"R09-R10",dict(ranges=w.ranges,bounds=ans),classes=classes)
        return ans

    def run(self):
        rewrites=[]
        src=normalize(self.p,rewrites)
        w=World(self.p,self.a,src)
        self.emit(w,"R01",src,self.p["bindings"],self.a["aliases"],[],
                  [[i,self.p["spans"][i],owner] for i,owner,_ in src])
        result=self.branch(w)
        if src: self.notes.add("remaining unproved facts and guards deferred to exact grounding")
        return dict(rewrites=rewrites,facts=self.nodes,root=w.parent,unknown=sorted(self.notes),**result)
