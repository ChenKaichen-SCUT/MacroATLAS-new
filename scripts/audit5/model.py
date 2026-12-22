"""Complete R6 model recognition, separate from the producer and replay.

The audited grounding schema (construct) is in the trust base. Its inputs
come from the second source parser and verified allocation and catalog.
No solver, serializer, search driver or decision decoder is used as an oracle.
"""
from . import active
from collections import Counter
from functools import lru_cache
from itertools import product
import json
import sys
from pathlib import Path
from .source import sha,scope,check,declaration_types,UNARY,BINARY,unique

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/k) for k in ["method","baselines/oracle","baselines/atlas_b"]]
from release.encoding import construct


def read(path):
    return json.loads(path.read_bytes().decode(),object_pairs_hook=unique,parse_constant=lambda x:check(False,"JSON constant"))


def canonical(x):
    return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()


def same(left,right,where):
    check(canonical(left)==canonical(right),where)


def normalize(p):
    # Minimum period by comparing every residue. Then compare the infinite
    # continuation with each proposed start through one more whole period.
    out=[]
    for sign,j,x in p["traces"]:
        def val(t):
            return x[t] if t<len(x) else x[j+(t-j)%(len(x)-j)]
        d=next(k for k in range(1,len(x)-j+1) if all(val(t)==val(t+k) for t in range(j,len(x))))
        start=next(k for k in range(j+1) if all(val(t)==val(t+d) for t in range(k,len(x))))
        row=[sign,start,x[:start+d]]
        if row not in out: out.append(row)
    return out


def allocation(p,s,o,sd):
    """Rebuild signature bounds and the exact ordered, well-founded derivation."""
    n=p["n"]
    B,caps=scope(p,s)
    names,aliases=declaration_types(p)
    mandatory=Counter(names[k] for k in set(aliases.values()))
    minimum=n+sum(mandatory.values())
    def sig(count,request=None,extra=0,exact=False):
        request=count if request is None else request
        return dict(mandatory=count,requested=request,cap=max(request,count),
                    exact=exact,available=count+(extra if count<request else 0),raised=request<count)
    h=max(len(xs) for _,_,xs in p["traces"])
    signs=Counter(z[0] for z in p["traces"])
    single=sig(1,exact=True)
    sigs=dict(DAGNode=sig(minimum,s,B-minimum if caps else 0),Literal=sig(n),
              SeqIdx=sig(h,exact=True),Trace=sig(len(p["traces"])),LearnedLTL=single)
    sigs["ordering/Ord"]=single
    for sign,name in ((True,"PositiveTrace"),(False,"NegativeTrace")):
        if signs[sign]: sigs[name]=sig(signs[sign])
    leaves={f"x{i}" for i in range(n)}
    for name in leaves|{"user/"+v for v in names}: sigs[name]=single
    for op,cap in caps.items():
        sigs[op]=sig(mandatory[op],max(s-n,0) if len(caps)==1 else s,B-minimum)
        same(sigs[op]["cap"],cap,"operator cap")
    parent=Counter(v for i,v in p["names"].values())
    impossible=any(parent[k]>1 for k in names)
    a=dict(request=s,effective=B,signatures=sigs,bitwidth=4,overflow="wrap",
           aliases=aliases,types=names,mandatory=dict(mandatory),impossible=impossible,
           families=dict(T=h,PT=signs[True],NT=signs[False]))
    roots,required,targets=set(),set(),set()
    facts=[]
    def step(kind,value,token,deps=()):
        j=len(facts)
        facts.append(dict(id=j,kind=kind,value=value,scope=s,semantics=o["semantics"],
                          layer=int(bool(deps)),token=token,parents=list(deps),
                          domain="V" if kind=="ExistsGlobal" else "A",
                          consumer="binary bounds" if kind=="RootType" else "typing"))
        return j
    declared={key:step("ExistsGlobal",key,p["names"][key][0]) for key in names}
    for _,priority,owner,tree in p["facts"]:
        if owner or priority is not None: continue
        todo=[tree]
        while todo:
            t=todo.pop()
            if t[0]=="and":
                todo.extend((t[3],t[2]))
                continue
            if t[0] not in ("in","=") or t[2][0]!="id": continue
            arg,dest=t[2][2],t[3]
            if arg=="root" and dest[0]=="id":
                x=dest[2]
                if x not in names.keys()|caps.keys()|leaves|{"Literal"}: continue
                typ=names.get(x,"Literal" if x in leaves else x)
                roots.add(typ)
                deps=[]
                if x in names or x in leaves:
                    targets.add(aliases.get(x,x))
                    deps.append(step("RootIs",x,t[1]))
                    if x in declared: deps.append(declared[x])
                    step("Reach",x,t[1],deps)
                step("RootType",typ,t[1],deps)
            if (arg in leaves and dest[0]=="call" and dest[2] in ("childrenAndSelfOf","subNodes")
                    and dest[3][0][0]=="id" and dest[3][0][2]=="root"):
                required.add(arg)
                step("Reach",arg,t[1])
    u=int(bool(roots&UNARY))
    d=int(bool(roots&BINARY))
    ua=max(u,sum(t in UNARY and aliases[k]==k for k,t in names.items()))
    ceil=B-n if set(caps)&BINARY else 0
    low=max(d,len(required)-1)
    high=min(ceil,B-n-ua)
    bd=dict(L=max(1,len(required)),U=u,D=d,Uall=ua,ceiling=ceil,low=low,high=high,facts=facts,
            needEdge=not o["findAny"] and o["semantics"]=="atlas-release",
            conflict=impossible or low>high or len(roots)>1 or len(targets)>1)
    same(read(sd/"bounds.json"),dict(allocation=a,bounds=bd),"scope and inference")
    return a,bd


def action(w,shapes):
    if any(n>8 for n,j in shapes): return ("literal",w)
    result=[]
    for n,j in shapes:
        for child in product([0,1],repeat=n):
            bits=child
            for letter in reversed(w):
                if letter=="Neg":
                    bits=[1-x for x in bits]
                elif letter=="X":
                    bits=[bits[t+1 if t+1<n else j] for t in range(n)]
                else:
                    bits=[int((any if letter=="F" else all)(bits[min(t,j):])) for t in range(n)]
            result.append("".join(map(str,bits)))
    return tuple(result)


def reduced(s):
    # Rewrite closed adjacent identities, independent of catalog construction.
    # Cancel paired complements first. Normalisation order is replayed by
    # taking the leftmost reducible pair.
    for i,k in enumerate(s[:-1]):
        if k==s[i+1] and k!="X":
            return reduced(s[:i]+s[i+(2 if k=="Neg" else 1):])
    return s


def reference_types(shapes):
    """Independent finite generators. At most two prefix and two ring bits
    realise all b, future and recurrent-value sets, regardless of length."""
    types=set()
    for n,j in shapes:
        pre,loop=min(2,j),min(2,n-j)
        for x in product((0,1), repeat=pre+loop):
            tail=sum(1<<v for v in set(x[pre:]))
            for h,b in enumerate(x):
                future=sum(1<<v for v in set(x[min(h,pre):]))
                types.add((b,future,tail))
    return tuple(sorted(types))


def reference_action(w,types):
    """Dualise to literal normal form. The innermost alternating pair
    decides eventual permanence/recurrence and has constant output."""
    neg=False
    prefix=[]
    for op in w:
        if op=="Neg":
            neg=not neg
        else:
            check(op in ("F","G"),"unsupported profile")
            symbol=("G" if op=="F" else "F") if neg else op
            if not prefix or prefix[-1]!=symbol: prefix.append(symbol)
    def evaluate(b,s,c):
        if not prefix: return int(b!=neg)
        mask=s if len(prefix)==1 else c
        desired=1 if neg else 2
        return int(bool(mask & desired) if prefix[-1]=="F" else mask==desired)
    return tuple(evaluate(*t) for t in types)


def directory(p,a,o,sd,used):
    """Infer observations from the parent chain of every free label occurrence."""
    shapes=sorted({(len(v),j) for _,j,v in normalize(p)})
    alpha=sorted(UNARY&set(p["ops"]))
    types=reference_types(shapes) if "X" not in alpha else ()
    events=[]
    def root(t):
        return t[0]=="id" and t[2]=="root" and str(t[1]) not in p["bindings"]
    def visit(t,trail=()):
        op,i,y=t[:3]
        if op=="id" and str(i) not in p["bindings"] and y in UNARY:
            def mark(domain,kind):
                events.append(dict(token=i,label=y,domain=domain,observation=kind))
            parent=trail[-1] if trail else None
            if (parent and parent[0] in ("=","!=","in","notin")
                    and root(parent[2]) and parent[3] is t):
                mark("root","head")
                if parent[0] in ("=","!="): mark("V","frequency")
                return
            domain="V"
            if parent and parent[0]=="&":
                other=parent[2] if parent[3] is t else parent[3]
                if other[0]=="call" and other[2] in ("subNodes","childrenAndSelfOf") and root(other[3][0]):
                    domain="A"
                    parent=trail[-2] if len(trail)>1 else None
            if parent and parent[0] in ("#","one","lone","some","no","minsome","maxsome","softno"):
                mark(domain,"frequency")
            else: mark("V","incidence")
            return
        if op=="call": children=t[3]
        elif op=="set" or op.startswith("q"): children=[g[3] for g in y]+[t[3]]
        else: children=[v for v in t[2:] if isinstance(v,list)]
        for v in children: visit(v,trail+(t,))
    for _,gs,_,t in p["defs"].values():
        for g in gs: visit(g[3])
        visit(t)
    for *_,t in p["facts"]: visit(t)
    for i,g in enumerate(p["objectives"]):
        if g.get("op") in UNARY:
            events.append(dict(json=i,label=g["op"],domain="V",observation="frequency"))
    def labels(kind):
        return sorted({e["label"] for e in events if e["observation"]==kind})
    points,heads,freq=map(labels,("incidence","head","frequency"))
    exact=[e["token"] for e in events if e["observation"]=="incidence"]
    policy=o["blockWidth"]
    width=1 if policy=="narrow" else (1 if points and len(set(alpha)-set(points))<2 else 4) if policy=="enhanced" else int(policy)
    width=min(width,max(a["effective"]-p["n"],1))
    core=dict(version="R6-private-v2",source=p["sourceHash"],request=p["requestHash"],
              positional=points,headTests=heads,types=types,shapes=shapes,config=o,allocation=a,
              consumers=events,normalizer="primitive-rotate-1",width=width,frequencies=freq)
    plan=dict(**core,keyHash=sha(json.dumps(core,sort_keys=True).encode()),
              protected=["Z","identity","crossing","port-in-degree!=1","binary","literal"],
              filters={"HEIGHT":"interval must fit below head","CONTEXT":"disabled: no root obligation for Z"},
              observers=["length","tested head predicates","positional labels","nonempty","topology","identity","all scores and locks"],
              state="specified head predicates and positional incidence",explicitTokens=exact,
              reason="positional unary observations" if exact else "exact interface, private chains")
    same(read(sd/"observation-plan.json"),plan,"consumer plan")
    if not used: return plan,None
    book=read(sd/"representative-proof.json")
    universal=reference_types([(4,2)])
    global_keys=set()
    words=[s for k in range(plan["width"]+1) for s in product(alpha,repeat=k)]
    same(words,[r["word"] for r in book["records"]],"word inventory")
    g,h={},{}
    for word,item in zip(words,book["records"]):
        obs=(len(word),bool(word),tuple(word[:1]==(x,) for x in sorted(heads)),
             tuple(word.count(x) for x in sorted(freq)),
             tuple(tuple(j for j,v in enumerate(word) if v==x) for x in sorted(points)))
        if types: global_keys.add((obs,reference_action(word,universal)))
        norm=reduced(word)
        rep=g.setdefault((obs,norm if o["firstQuotient"]=="on" else word),word)
        sem=rep
        if o["sampleQuotient"]=="on":
            sem=reference_action(rep,types) if types else action(rep,shapes)
        final=h.setdefault((obs,sem),rep)
        same(item,dict(observations=obs,normal=norm,word=word,globalWord=rep,representative=final,
                       tableHash=sha(json.dumps(sem).encode())),"representative proof")
    kept=list(h.values())
    saved=[(op,) for op in alpha if (op,) not in kept]
    original=book
    if "materialization" in o:
        same(book["work"],active.work(plan,book),"table constructions")
        original={k:v for k,v in book.items() if k!="work"}
    same(original,dict(words=kept,raw=len(words),globalCount=len(g),sampleCount=len(h),
                   records=book["records"],exterior=saved,
                   allEightCount=len(global_keys) if types else None),"classes")
    return plan,book


def render(definitions,facts,language):
    # Reconstruct the only allowed text from the gate list. No caller-chosen
    # names, imported files, comments, extra equations, scopes or commands.
    used=Counter(map(abs,facts))
    for v in range(len(definitions)-1,1,-1):
        if used[v]:
            used.update(map(abs,definitions[v][1]))
    smt=language=="smt"
    atoms={1:"true" if smt else "(some Cell)"}
    def resolve(x):
        if x>0: return atoms[x]
        if smt and x==-1: return "false"
        return ("(not " if smt else "(! ")+atoms[-x]+")"
    records,fields=[],[]
    for i,(op,args) in enumerate(definitions[2:],2):
        check(op in ("iff","var","and") and all(0<abs(t)<i for t in args),"gate")
        if not used[i] and op!="var": continue
        key=f"b{i}"
        if smt:
            if op=="var": records.append(f"(declare-fun {key} () Bool)")
            else:
                code="and" if op=="and" else "="
                records.append(f"(define-fun {key} () Bool ({code} {' '.join(map(resolve,args))}))")
            atoms[i]=key
        else:
            if op!="var":
                code=" && " if op=="and" else " <=> "
                rhs="("+code.join(resolve(t) for t in args)+")"
                if used[i]<2 and len(rhs)<400:
                    atoms[i]=rhs
                    continue
                records.append(f"((some {key}) <=> {rhs})")
            atoms[i]=f"(some {key})"
            fields.append(key)
    if smt:
        records+=["(assert "+resolve(x)+")" for x in facts if x!=1]
        return "\n".join(["(set-logic QF_UF)"]+records+["(check-sat)",""])
    records+=[resolve(x) for x in facts if x!=1]
    body="\n".join("  "+x for x in records)
    head=", ".join(fields)+": set Cell" if fields else ""
    return "one sig Cell { "+head+" }\nfact {\n"+body+"\n}\nrun {} for 1 Cell, 2 Int\n"


def check_layout(p,a,o,plan,book,q,c,actual,r):
    n,B=p["n"],a["effective"]
    count=q.get("m",B-n)
    B=n+count
    keys=list(c.inputs)
    ports={"macro":("port/",),"atlas-b":("l/","r/"),"smt":("arc/",)}
    expected=dict(scope=a["request"],effective=B,slots=count,inputs=len(keys),
                  portInputs=sum(k.startswith(ports[o["engine"]]) for k in keys),
                  matrixBytes=8*B**2,prefix=q["b"],width=None,bytes=len(actual))
    if plan:
        cuts=Counter(len(w) for w in book["words"] if w)
        private=reserve=internal=0
        for k in keys:
            if not k.startswith("block/"): continue
            _,slot,text=k.split("/")
            w=text.split(",")
            if w[0] in BINARY: continue
            check(n+len(w)-1<=int(slot)<B,"placement")
            internal+=len(w)-1
            if w in book["exterior"]: reserve+=1
            else:
                check(w in book["words"],"nonrepresentative")
                private+=1
        expected.update(width=plan["width"],raw=book["raw"],first=book["globalCount"],
                        remaining=book["sampleCount"],allEight=book["allEightCount"],
                        representativeInputs=private,exteriorInputs=reserve,unaryInputs=private+reserve,
                        perLength={str(i):cuts[i] for i in range(1,1+plan["width"])},
                        internalIncidences=internal,
                        blockGuards=sum(t.split("/")[-1] in {"packed","private","exterior"} for t,_ in c.facts),
                        temporalAssertions=len(normalize(p)))
    if "materialization" in o:
        extra=active.physical(p,a,q,plan)
        check(expected["portInputs"]==extra["estimatedPorts"],"ports")
        gates=len(c.defs)-2
        check(gates<=active.limits()["GATE_LIMIT"],"gate capacity")
        expected.update(**extra,gates=gates,temporalGates=c.temporal_count,
                        symbolicProfiles=c.profile_count,semanticB=a["effective"])
    same(r["layout"],expected,"decision layout")


def segmentation(g,mask,c,bit,plan,book):
    # Repartition the actual graph from the outside. No production eligibility
    # predicate, word selection or region reconstruction is imported.
    nodes=g["nodes"]
    incoming=Counter(u for _,args in nodes for u in args)
    incoming[g["root"]]+=1
    cross={j for i,(_,ys) in enumerate(nodes) for j in ys if not mask[i] and mask[j]}
    occupied=set(g["names"].values())
    private={i for i,(op,_) in enumerate(nodes) if op in UNARY and mask[i] and
             incoming[i]==1 and i not in occupied|cross}
    covered=set()
    unary=[]
    blocks=[]
    for i in reversed(range(len(nodes))):
        op,args=nodes[i]
        if i in covered or not args: continue
        slots=[i]
        if i in private:
            while len(slots)<plan["width"]:
                child=nodes[slots[-1]][1][0]
                if child not in private: break
                check(child==slots[-1]-1,"block numbering")
                slots.append(child)
        covered.update(slots)
        word=[nodes[h][0] for h in slots]
        key=f"block/{i}/"+",".join(word)
        check(key in c.inputs and bit(c.inputs[key]),"actual tile")
        if op in BINARY: continue
        others=[]
        if i in private:
            check(word in book["words"],"noncanonical private label")
            others=[r["word"] for r in book["records"] if r["representative"]==word and r["word"]!=word]
        unary.append(dict(slots=slots,word=word,length=len(slots),private=i in private,alternatives=others))
        if len(slots)>1: blocks.append(dict(slots=slots,word=word))
    hidden={i for b in blocks for i in b["slots"]}
    return dict(blocks=blocks[::-1],unary=unary[::-1],crossings=sorted(cross),private=len(hidden),
                explicit=sorted(set(range(len(mask)))-hidden),reason=plan["reason"])


def validate_model(p,a,o,plan,book,q,actual,r,sd):
    if "materialization" in o:
        width=active.physical(p,a,q,plan)["w"]
        m=construct(p,a,o,plan,book,physical=width,gate_limit=active.limits()["GATE_LIMIT"])
        active.predicate(m,q)
    else:
        m=construct(p,a,o,plan,book)
        m.request(q)
    same(read(sd/"goals.json"),dict(levels=m.levels,terms=list(m.terms.values())),"ranks and occurrences")
    c=m.c
    check_layout(p,a,o,plan,book,q,c,actual,r)
    expected=render(c.defs,[y for _,y in c.facts],o["engine"])
    check(actual==expected.encode(),"complete decision correspondence")
    same(sha(canonical(dict(inputs=c.inputs,definitions=c.defs,assertions=c.facts))),r["circuit"],"equation manifest")
    same(sha(actual),r["modelHash"],"file digest")
    ids=r["assignment"]
    if r["status"]=="UNSAT":
        check(ids==[],"unexpected assignment")
        return m
    check(ids==sorted(set(ids)) and all(type(i) is int and 2<=i<len(c.defs) for i in ids),"assignment domain")
    inputs=set(ids)
    values={1}
    def bit(x): return (abs(x) in values)==(x>0)
    for j,(op,ins) in enumerate(c.defs[2:],2):
        if (j in inputs if op=="var" else all(map(bit,ins)) if op=="and" else bit(ins[0])==bit(ins[1])):
            values.add(j)
    check(all(bit(x) for _,x in c.facts),"assignment violates model")
    if o["engine"]!="smt":
        declared={int(s[1:]) for s in expected.split("{",1)[1].split("}")[0].split(":")[0].replace(","," ").split()}
    else:
        declared=set(c.inputs.values())
    same(ids,sorted(values&declared),"solver assignment")
    direct=[[z["priority"],z["direction"],sum(map(bit,z["bits"]))] for z in m.terms.values()]
    same(direct,r["candidate"]["values"]["components"],"all contributions")
    g=r["candidate"]["witness"]
    def members(key): return {k for k,t in m.v[key].items() if bit(t)}
    same(sorted(i for i, in members("DAGNode")),list(range(len(g["nodes"]))),"objects")
    check(members("root")=={(g["root"],)},"actual root")
    for op in p["ops"]:
        check(members(op)=={(i,) for i,(x,_) in enumerate(g["nodes"]) if op==x},"actual labels")
    for index,role in enumerate("lr"):
        check(members(role)=={(i,ys[index]) for i,(_,ys) in enumerate(g["nodes"]) if len(ys)>index},"actual ports")
    for name,v in g["names"].items():
        check(members(name)==(set() if v is None else {(v,)}),"actual names")
    if plan:
        mask=r["candidate"]["values"]["mask"]
        same(r["candidate"]["regions"],segmentation(g,mask,c,bit,plan,book),"region correspondence")
    return m
