"""Complete R5 model recognition, separate from the producer and replay.

The audited grounding schema (construct) is in the trust base. Its inputs
come from the second source parser and verified allocation and catalog.
No solver, serializer, search driver or decision decoder is used as an oracle.
"""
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
from release.domain import allocate,bound
from release.blocks import analyze


def read(path):
    return json.loads(path.read_bytes().decode(),object_pairs_hook=unique)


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
    n=p["n"]
    a=allocate(p,s)
    B,caps=scope(p,s)
    same(B,a["effective"],"effective scope")
    same(caps,{op:a["signatures"][op]["cap"] for op in p["ops"]},"operator scope")
    bd=bound(p,a,o["semantics"],not o["findAny"])
    same(read(sd/"bounds.json"),dict(allocation=a,bounds=bd),"scope and inference")
    names,aliases=declaration_types(p)
    roots,required,targets=set(),set(),set()
    leaves={f"x{i}" for i in range(n)}
    def inspect(t):
        if t[0]=="and":
            inspect(t[2])
            inspect(t[3])
        if t[0] not in ("=","in") or t[2][0]!="id": return
        arg=t[2][2]
        dest=t[3]
        if arg=="root" and dest[0]=="id":
            x=dest[2]
            if x in names or x in p["ops"] or x=="Literal" or x in leaves:
                roots.add(names.get(x,"Literal" if x in leaves else x))
                if x in names or x in leaves: targets.add(aliases.get(x,x))
        if arg in leaves and dest[0]=="call" and dest[2] in ("childrenAndSelfOf","subNodes") and dest[3][0][0]=="id" and dest[3][0][2]=="root":
            required.add(arg)
    for _,k,owner,t in p["facts"]:
        if k is None and not owner: inspect(t)
    u=int(bool(roots&UNARY))
    d=int(bool(roots&BINARY))
    ua=max(u,sum(t in UNARY and aliases[k]==k for k,t in names.items()))
    ceil=B-n if set(p["ops"]) & BINARY else 0
    low=max(d,len(required)-1)
    high=min(ceil,B-n-ua)
    parent=Counter(v for i,v in p["names"].values())
    impossible=any(parent[k]>1 for k in names)
    same((bd["L"],bd["U"],bd["D"],bd["Uall"],bd["ceiling"],bd["low"],bd["high"],bd["conflict"]),
         (max(1,len(required)),u,d,ua,ceil,low,high,impossible or low>high or len(roots)>1 or len(targets)>1),"inferred interval")
    for j,step in enumerate(bd["facts"]):
        check(j==step["id"] and all(0<=i<j and bd["facts"][i]["layer"]<step["layer"] for i in step["parents"]),"cyclic fact")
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


def directory(p,a,o,sd,used):
    plan=analyze(p,a,o)
    same(read(sd/"observation-plan.json"),plan,"consumer plan")
    shapes=sorted({(len(v),j) for _,j,v in normalize(p)})
    same(plan["shapes"],shapes,"shape")
    if not used:
        return plan,None
    book=read(sd/"representative-proof.json")
    alpha=sorted(UNARY&set(p["ops"]))
    freq=set(plan["frequencies"])
    # Prove the unprotected fragment using a different, parent-sensitive walk.
    if plan["width"]>1:
        def visit(t,trail):
            op,i,y=t[:3]
            if op=="id" and str(i) not in p["bindings"] and y in UNARY:
                parent=trail[-1] if trail else None
                if parent and parent[0] in ("=","!=","in","notin") and parent[2][0]=="id" and parent[2][2]=="root" and str(parent[2][1]) not in p["bindings"] and parent[3] is t:
                    if parent[0] in ("=","!="):
                        check(y in freq,"equality needs full label multiplicity")
                    return
                if parent and parent[0]=="&":
                    other=parent[2] if parent[3] is t else parent[3]
                    check(other[0]=="call" and other[2] in ("subNodes","childrenAndSelfOf") and other[3][0][0]=="id" and other[3][0][2]=="root" and str(other[3][0][1]) not in p["bindings"],"count domain")
                    parent=trail[-2] if len(trail)>1 else None
                check(parent and parent[0] in ("#","one","lone","some","no","minsome","maxsome","softno") and y in freq,"unsafe incidence")
            if op=="call": children=t[3]
            elif op=="set" or op.startswith("q"): children=[g[3] for g in y]+[t[3]]
            else: children=[v for v in t[2:] if isinstance(v,list)]
            for v in children: visit(v,trail+[t])
        for *_,t in p["facts"]: visit(t,[])
        for _,gs,_,t in p["defs"].values():
            visit(t,[])
            for g in gs: visit(g[3],[])
        for g in p["objectives"]:
            if g.get("op") in UNARY: check(g["op"] in freq,"missing score")
    words=[s for k in range(plan["width"]+1) for s in product(alpha,repeat=k)]
    same(words,[r["word"] for r in book["records"]],"word inventory")
    g,h={},{}
    for word,item in zip(words,book["records"]):
        obs=len(word),bool(word),word[:1],tuple(word.count(x) for x in sorted(freq))
        norm=reduced(word)
        rep=g.setdefault((obs,norm if o["firstQuotient"]=="on" else word),word)
        sem=action(rep,shapes) if o["sampleQuotient"]=="on" else rep
        final=h.setdefault((obs,sem),rep)
        same(item,dict(observations=obs,normal=norm,word=word,globalWord=rep,representative=final,
                       tableHash=sha(json.dumps(sem).encode())),"representative proof")
    same((book["raw"],book["globalCount"],book["sampleCount"],book["words"]),
         (len(words),len(g),len(h),list(h.values())),"classes")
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


def validate_model(p,a,o,plan,book,q,actual,r,sd):
    m=construct(p,a,o,plan,book)
    m.request(q)
    same(read(sd/"goals.json"),dict(levels=m.levels,terms=list(m.terms.values())),"ranks and occurrences")
    c=m.c
    expected=render(c.defs,[y for _,y in c.facts],o["engine"])
    check(actual==expected.encode(),"complete decision correspondence")
    same(sha(canonical(dict(inputs=c.inputs,definitions=c.defs,assertions=c.facts))),r["circuit"],"equation manifest")
    same(sha(actual),r["modelHash"],"file digest")
    ids=r["assignment"]
    if r["status"]=="UNSAT":
        check(ids==[],"unexpected assignment")
        return m
    check(ids==sorted(set(ids)) and all(2<=i<len(c.defs) for i in ids),"assignment domain")
    values={1}
    def bit(x): return (abs(x) in values)==(x>0)
    for j,(op,ins) in enumerate(c.defs[2:],2):
        if (j in ids if op=="var" else all(map(bit,ins)) if op=="and" else bit(ins[0])==bit(ins[1])):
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
    if o["engine"]=="macro":
        blocks=[]
        for k,t in c.inputs.items():
            if bit(t) and k.startswith("block/") and "," in k:
                _,i,word=k.split("/")
                w=word.split(",")
                slots=[int(i)-d for d in range(len(w))]
                blocks.append(dict(slots=slots,word=w))
        mask=r["candidate"]["values"]["mask"]
        cross={j for i,(_,ys) in enumerate(g["nodes"]) for j in ys if not mask[i] and mask[j]}
        hidden={i for b in blocks for i in b["slots"]}
        check(not hidden.intersection(cross),"hidden address")
        same(r["candidate"]["regions"],dict(blocks=blocks,crossings=sorted(cross),private=len(hidden),
             explicit=sorted(set(range(len(mask)))-hidden),reason=plan["reason"]),"region correspondence")
    return m
