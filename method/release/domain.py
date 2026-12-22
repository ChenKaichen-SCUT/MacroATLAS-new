"""Primitive hierarchy, monotone evidence, real graph checks."""
from collections import Counter
from .frontend import BINARY,UNARY,identities
from .relations import Program,atoms,operands
from .gates import Circuit


def allocate(p):
    s=p["B"]
    n = p["n"]
    types,bases = identities(p)
    roots = Counter(types[k] for k in types if k==bases[k])
    minimum = sum(roots.values())+n
    B = max(s,minimum)
    initial = max(0,s-n) if len(p["ops"])==1 else s
    sigs = {}
    def put(key,low,request,reserve,exact=False):
        cap=max(low,request)
        sigs[key]=dict(mandatory=low,requested=request,cap=cap,exact=exact,
                       available=low+reserve if cap>low else low,raised=cap>request)
    put("DAGNode",minimum,s,B-minimum if p["ops"] else 0)
    put("Literal",n,n,0)
    for op in p["ops"]:
        put(op,roots[op],initial,B-minimum)
    for k in types:
        put("user/"+k,1,1,0,True)
    for i in range(n):
        put(f"x{i}",1,1,0,True)
    h = max(len(z[2]) for z in p["traces"])
    put("SeqIdx",h,h,0,True)
    cnt = Counter(x[0] for x in p["traces"])
    put("Trace",len(p["traces"]),len(p["traces"]),0)
    for label,polarity in [("PositiveTrace",True),("NegativeTrace",False)]:
        if cnt[polarity]:
            put(label,cnt[polarity],cnt[polarity],0)
    for z in ("LearnedLTL","ordering/Ord"):
        put(z,1,1,0,True)
    # Time and sample singleton families are recorded parametrically.
    return dict(request=s,effective=B,signatures=sigs,bitwidth=4,overflow="wrap",
                aliases=bases,types=types,mandatory=dict(roots),
                families=dict(T=h,PT=cnt[True],NT=cnt[False]),
                impossible=any(v>1 and u in types for u,v in Counter(d[1] for d in p["names"].values()).items()))


def bound(p,a,checkpoint=None):
    from .inference import Analysis
    return Analysis(p,a,checkpoint).run()


def normalize(traces):
    result = []
    for sign,j,orig in traces:
        loop=orig[j:]
        period=next(k for k in range(1,len(loop)+1) if len(loop)%k==0 and loop[:k]*(len(loop)//k)==loop)
        while j and orig[j-1]==orig[j+period-1]:
            j-=1
        item=[sign,j,orig[:j+period]]
        if item not in result:
            result.append(item)
    return result


def pulse(op,a,b,j):
    """Temporal recurrence on concrete positions. Until starts at bottom."""
    if op=="X": return a[1:]+[a[j]]
    if op=="Neg": return [not x for x in a]
    if op in ("G","F","Until"):
        value=[op=="G"]*len(a)
        for _ in range(len(a)):
            more=value[1:]+[value[j]]
            if op=="G": value=[x and y for x,y in zip(a,more)]
            elif op=="F": value=[x or y for x,y in zip(a,more)]
            else: value=[z or (x and y) for z,x,y in zip(b,a,more)]
        return value
    return [{"And":x and y,"Or":x or y,"Imply":not x or y}[op] for x,y in zip(a,b)]


def classify(p,nodes,root):
    result=[]
    for sign,j,rows in p["traces"]:
        tables={}
        def get(i):
            if i not in tables:
                label,args=nodes[i]
                if args:
                    tables[i]=pulse(label,get(args[0]),get(args[-1]),j)
                else:
                    tables[i]=[s[int(label[1:])]=="1" for s in rows]
            return tables[i]
        for i in range(len(nodes)): get(i)
        result.append(get(root)[0]==sign)
    return result


def verify(p,a,g,diagnostic=False,checkpoint=None):
    nodes,root,names = g["nodes"],g["root"],g["names"]
    n=p["n"]
    def check(ok):
        if not ok: raise ValueError("illegal graph")
    check(n<=len(nodes)<=a["effective"] and type(root) is int and root in range(len(nodes)) and not a["impossible"])
    counts=Counter()
    for i,(op,children) in enumerate(nodes):
        if i<n:
            check(op==f"x{i}" and not children)
        else:
            check(op in p["ops"] and len(children)==1+(op in BINARY))
            check(all(type(u) is int and u in range(len(nodes)) for u in children))
            counts[op]+=1
            check(counts[op]<=a["signatures"][op]["cap"])
    typed=a["types"]|p["optional"]
    check(names.keys()==typed.keys())
    used={}
    for name,op in typed.items():
        u=names[name]
        if name in p["optional"] and u is None: continue
        check(type(u) is int and u in range(n,len(nodes)) and nodes[u][0]==op)
        key=a["aliases"].get(name,name)
        check(used.setdefault(u,key)==key and names[key]==u)
    c=Circuit(checkpoint)
    pr=Program(c,p,atoms(nodes,root,names,p["ops"]))
    check(all(i!=j for i,j in pr.plus))
    check(len(c.defs)==2)
    fields=pr.measures(lambda x:x==1)
    fields.update(structural=all(value==1 for _,value in c.facts),samples=classify(p,nodes,root))
    reached={u for u, in pr.reach}
    def metrics(pool):
        unary=sum(nodes[i][0] in UNARY for i in pool)
        binary=sum(nodes[i][0] in BINARY for i in pool)
        dup=sum(len(ch)==2 and ch[0]==ch[1] for i in pool for ch in [nodes[i][1]])
        edges=sum(i in pool for i,_ in pr.edge)
        check(edges==unary+2*binary-dup)
        return edges,unary+binary,binary
    ee,oo,bb=metrics(range(len(nodes)))
    er,oo_r,bb_r=metrics(reached)
    fields.update(Vall=len(nodes),Vreach=len(reached),Eall=ee,Ereach=er,APdeclared=n,APused=len(reached)-oo_r,
                  operatorAll=oo,operatorReach=oo_r,binaryAll=bb,binaryReach=bb_r,mask=[u in reached for u in range(len(nodes))])
    if not diagnostic: check(fields["structural"] and all(fields["samples"]))
    return fields
