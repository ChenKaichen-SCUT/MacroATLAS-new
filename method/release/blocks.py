"""Observation analysis, bounded private chains and proof-carrying deletion (P06-P09)."""
from hashlib import sha256
from itertools import product
import json
from .frontend import UNARY,BINARY,OBJECTIVE
from .domain import normalize,pulse
from .relations import combine


def reachable_types(shapes):
    """Bit masks 1={false}, 2={true}, 3={false,true}.  No X in the alphabet."""
    types=set()
    for n,j in shapes:
        if not 0<=j<n: raise ValueError("invalid shape")
        for loop in ((1,2) if n-j==1 else (1,2,3)):
            for bit in (0,1):
                if loop & (1<<bit):
                    types.add((bit,loop,loop))
                if j>=1:
                    types.add((bit,loop | (1<<bit),loop))
                if j>=2:
                    types.add((bit,3,loop))
    return tuple(sorted(types))


def profile_action(word,types):
    """Exact pointwise F/G/Neg action including all possible child vectors."""
    result=[]
    for bit,future,loop in types:
        for op in reversed(word):
            if op=="Neg":
                bit=1-bit
                future=(0,2,1,3)[future]
                loop=(0,2,1,3)[loop]
            elif op in ("F","G"):
                bit=int(future>=2 if op=="F" else future==2)
                ring=int(loop>=2 if op=="F" else loop==2)
                loop=1<<ring
                future=loop | (1<<bit)
            else:
                raise ValueError("not a profile operator")
        result.append(bit)
    return tuple(result)


def analyze(p,a,opts):
    """Topology and binding observations are free because replacements are positional.

    A unary label can distinguish a replacement. Watch the actual occurrence
    (including guards). Only label counts on V or A and root tests get local
    summaries. Unclassified membership is a request for literal incidence.
    """
    watched,exact,consumers = set(),[],[]
    def identifier(x):
        return x[2] if x[0]=="id" and str(x[1]) not in p["bindings"] else None
    def reached(x):
        return x[0]=="call" and x[2] in ("subNodes","childrenAndSelfOf") and identifier(x[3][0])=="root"
    def record(x,domain,kind):
        label=identifier(x)
        consumers.append(dict(token=x[1],label=label,domain=domain,observation=kind))
        if kind=="frequency": watched.add(label)
        if kind=="incidence": exact.append(x[1])
    def walk(x):
        o,i,y=x[:3]
        if o in ("in","=","!=","notin") and identifier(y)=="root" and identifier(x[3]) in UNARY:
            record(x[3],"root","head")
            # Equality with a type is singleton equality over all of V.
            if o in ("=","!="):
                record(x[3],"V","frequency")
            return
        if o in ("#","one","lone","some","no",*OBJECTIVE):
            v=x[-1]
            if identifier(v) in UNARY:
                record(v,"V","frequency")
                return
            if v[0]=="&":
                for t,u in ((v[2],v[3]),(v[3],v[2])):
                    if identifier(t) in UNARY and reached(u):
                        record(t,"A","frequency")
                        return
        if o=="id":
            if identifier(x) in UNARY: record(x,"V","incidence")
        elif o=="call":
            for arg in x[3]: walk(arg)
        elif o=="set" or o.startswith("q"):
            for g in y: walk(g[3])
            walk(x[3])
        else:
            for sub in x[2:]:
                if isinstance(sub,list): walk(sub)
    for _,gs,_,body in p["defs"].values():
        for g in gs: walk(g[3])
        walk(body)
    for _,_,_,body in p["facts"]:
        walk(body)
    for i,g in enumerate(p["objectives"]):
        if g.get("op") in UNARY:
            watched.add(g["op"])
            consumers.append(dict(json=i,label=g["op"],domain="V",observation="frequency"))
    shapes=sorted({(len(ys),j) for _,j,ys in normalize(p["traces"])})
    # Keep each unclassified label's membership at every position. This need
    # not expose every other label, e.g. an NNF test observes Neg, not F/G.
    points=sorted({x["label"] for x in consumers if x["observation"]=="incidence"})
    heads=sorted({x["label"] for x in consumers if x["observation"]=="head"})
    free=set(UNARY).intersection(p["ops"]).difference(points)
    policy=opts.get("blockWidth","narrow")
    if policy=="enhanced":
        ceiling=1 if exact and len(free)<2 else 4
    elif policy in ("narrow","1","2","3","4"):
        ceiling=1 if policy=="narrow" else int(policy)
    else:
        raise ValueError("unknown width policy")
    width=min(ceiling,max(1,a["effective"]-p["n"]))
    types=reachable_types(shapes) if "X" not in p["ops"] else ()
    key=dict(version="R6-private-v2",source=p["sourceHash"],request=p["requestHash"],
             positional=points,headTests=heads,types=types,
             shapes=shapes,config=opts,allocation=a,consumers=consumers,
             normalizer="primitive-rotate-1",width=width,frequencies=sorted(watched))
    return dict(**key,keyHash=sha256(json.dumps(key,sort_keys=True).encode()).hexdigest(),
                protected=["Z","identity","crossing","port-in-degree!=1","binary","literal"],
                filters={"HEIGHT":"interval must fit below head","CONTEXT":"disabled: no root obligation for Z"},
                observers=["length","tested head predicates","positional labels","nonempty","topology","identity","all scores and locks"],
                state="specified head predicates and positional incidence",explicitTokens=exact,
                reason="positional unary observations" if exact else "exact interface, private chains")


def normal(word):
    stack=[]
    for op in word:
        if stack and stack[-1]==op and op in ("F","G","Neg"):
            if op=="Neg": stack.pop()
        else:
            stack.append(op)
    return tuple(stack)


def action(word,shapes):
    tables=[]
    for length,start in shapes:
        if length>8:
            return ("literal",word)
        for vector in product([False,True],repeat=length):
            bits=list(vector)
            for op in reversed(word):
                bits=pulse(op,bits,None,start)
            tables.append("".join("1" if b else "0" for b in bits))
    return tuple(tables)


def catalog(p,plan):
    opts=plan["config"]
    shape=plan["shapes"]
    unary=sorted(set(p["ops"])&set(UNARY))
    # Generate all blocks before applying either filter. Never prune a suffix.
    first,second,mapping={},{},[]
    full=set()
    universal=reachable_types([(4,2)]) if plan["types"] else ()
    # The lifetime of these tables is exactly this traversal. The only
    # reusable object is the completed directory under plan.keyHash.
    pure={}
    sampled=opts["sampleQuotient"]=="on"
    literal=not universal and any(n>8 for n,_ in shape)
    counters=dict(tables=0,transitions=0,projections=0,misses=0,hits=0,
                  duplicates=0,literals=0,sampleOnly=None)
    indices=tuple(universal.index(t) for t in plan["types"])
    context=("action-v1","primitive-rotate-1",tuple(unary),"strong-lasso",universal or tuple(shape))
    def lookup(word):
        key=context,word
        if key in pure:
            counters["hits"]+=1
            return pure[key]
        counters["misses"]+=1
        if literal:
            counters["literals"]+=1
            result=None,("literal",word)
        elif universal:
            table=profile_action(word,universal)
            counters["tables"]+=1
            counters["transitions"]+=len(word)*len(universal)
            row=None
            if sampled:
                row=tuple(table[i] for i in indices)
                counters["projections"]+=1
            result=table,row
        else:
            result=None,action(word,shape)
            counters["tables"]+=1
            counters["transitions"]+=len(word)*sum(n*(1<<n) for n,j in shape)
        pure[key]=result
        return result

    for length in range(plan["width"]+1):
        for word in product(unary,repeat=length):
            freq=tuple(word.count(x) for x in plan["frequencies"])
            head=tuple(bool(word) and word[0]==x for x in plan["headTests"])
            pos=tuple(tuple(j for j,v in enumerate(word) if v==x) for x in plan["positional"])
            obs=(len(word),bool(word),head,freq,pos)
            descriptor=normal(word)
            gkey=(obs,descriptor if opts["firstQuotient"]=="on" else word)
            global_word=first.setdefault(gkey,word)
            table=global_word
            if universal or sampled:
                all_states,local=lookup(global_word)
                if universal: full.add((obs,all_states))
                if sampled: table=local
            final=second.setdefault((obs,table),global_word)
            mapping.append(dict(word=word,globalWord=global_word,representative=final,
                                observations=obs,normal=descriptor,
                                tableHash=sha256(json.dumps(table).encode()).hexdigest()))
    # Only *private* positions may use the equivalence relation. On a
    # singleton ring F and G coincide, even if an exterior identity needs G.
    kept=set(second.values())
    exterior=[(x,) for x in unary if (x,) not in kept]
    counters["duplicates"]=counters["misses"]-len(pure)
    if universal and sampled: counters["sampleOnly"]=len(full)-len(second)
    result=dict(raw=len(mapping),globalCount=len(first),sampleCount=len(second),
                allEightCount=len(full) if universal else None,exterior=exterior,
                records=mapping,words=list(second.values()))
    if "materialization" in opts:
        result["work"]=counters
    return result


def tile(c,p,a,v,plan,book,physical=None):
    n,capacity=p["n"],a["effective"] if physical is None else physical
    heads,occupancy,blocks={},[[] for _ in range(capacity)],{}
    internal=[]
    labels={o:[] for o in p["ops"]}
    left,right=[],[]
    vocabulary=[tuple(w) for w in book["words"]+book["exterior"] if w]+[(o,) for o in p["ops"] if o in BINARY]
    for i in range(n,capacity):
        blocks[i]=[]
        for word in vocabulary:
            bottom=i+1-len(word)
            if bottom<n: continue
            key=f"block/{i}/"+",".join(word)
            choice=c.variable(key)
            blocks[i].append((key,word,choice,bottom))
            for d,op in enumerate(word):
                occupancy[i-d].append(choice)
                labels[op].append(((i-d,),choice))
                if i-d>bottom:
                    internal.append(((i-d,i-d-1),choice))
        heads[i]=c.any(ch for _,_,ch,_ in blocks[i])
    for i in range(n,capacity):
        c.unique(f"tile/{i}",occupancy[i],None)
        live=c.any(occupancy[i])
        v["DAGNode"][i,]=live
        c.add(f"prefix/{i}",c.any((-live,v["DAGNode"][i-1,])))
        for role,ports in (("l",left),("r",right)):
            starts=[ch for top in range(i,min(capacity,i+plan["width"])) for _,w,ch,base in blocks[top]
                    if base==i and (role=="l" or w[0] in BINARY)]
            if not starts: continue
            choices=[]
            for j in range(i):
                b=c.variable(f"port/{i}/{role}/{j}")
                choices.append(b)
                c.add(f"address/{i}/{role}/{j}",c.any((-b,heads.get(j,1))))
                ports.append(((i,j),b))
            c.unique(f"port/{i}/{role}",choices,c.any(starts))
    for o,entries in labels.items(): v[o]=combine(c,entries)
    v["l"]=combine(c,left+internal)
    v["r"]=combine(c,right)
    return blocks


def protect(c,p,a,v,pr,blocks,plan,book):
    eligible={}
    for i in blocks:
        root=v["root"][i,]
        incoming=[(src,arc) for side in "lr" for (src,j),arc in v[side].items() if j==i]
        addresses=[v[k].get((i,),-1) for k in a["types"]|p["optional"]]
        unique=-c.at_least([root]+[arc for src,arc in incoming],2)
        inside=c.all(c.any((-arc,pr.reach.get((src,),-1))) for src,arc in incoming)
        unary=c.any(v[o].get((i,),-1) for o in p["ops"] if o in UNARY)
        eligible[i]=c.all((unary,pr.reach.get((i,),-1),inside,unique,-c.any(addresses)))
        c.add(f"entry/{i}",c.any([-root]+[bits for _,_,bits,_ in blocks[i]]))
    for top,choices in blocks.items():
        for key,word,bit,bottom in choices:
            if word in map(tuple,book["exterior"]):
                c.add(key+"/exterior",c.any((-bit,-eligible[top])))
            if len(word)>1:
                c.add(key+"/private",c.any((-bit,c.all(eligible[j] for j in range(bottom,top+1)))))
            if len(word)<plan["width"] and word[0] in UNARY:
                # Maximal from the outer end. Partial final blocks end at an anchor.
                more=c.any(c.all((v["l"].get((bottom,j),-1),eligible[j])) for j in eligible if j<bottom)
                c.add(key+"/packed",-c.all((bit,eligible[top],more)))


def regions(g,result,chosen,plan,book):
    nodes=g["nodes"]
    incidence=[0]*len(nodes)
    incidence[g["root"]]+=1
    cross=set()
    for i,(_,args) in enumerate(nodes):
        for j in args:
            incidence[j]+=1
            if not result["mask"][i] and result["mask"][j]:
                cross.add(j)
    compressed=[]
    unary=[]
    names=set(g["names"].values())
    for name in chosen:
        if name.startswith("block/"):
            _,top,word=name.split("/")
            word=word.split(",")
            top=int(top)
            slots=list(range(top,top-len(word),-1))
            if word[0] in UNARY:
                free=all(i not in names and result["mask"][i] and i not in cross and incidence[i]==1 for i in slots)
                others=[r["word"] for r in book["records"] if list(r["representative"])==word
                        and list(r["word"])!=word] if free else []
                unary.append(dict(slots=slots,length=len(word),word=word,private=free,alternatives=others))
            if len(word)>1:
                for d,i in enumerate(slots):
                    if (i in cross or incidence[i]!=1 or i in g["names"].values() or not result["mask"][i]
                            or word[d]!=nodes[i][0] or d and nodes[i+1][1]!=[i]):
                        raise ValueError("block round trip")
                compressed.append(dict(slots=slots,word=word))
    private={i for b in compressed for i in b["slots"]}
    return dict(blocks=compressed,unary=unary,private=len(private),crossings=sorted(cross),
                explicit=sorted(set(range(len(nodes)))-private),reason=plan["reason"])
