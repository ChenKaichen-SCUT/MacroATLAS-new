"""Complete prefix model recognition, separate from the producer and replay.

The audited grounding schema (construct) is in the trust base. Its inputs
come from the second source parser and verified allocation.
No solver, serializer, search driver or decision decoder is used as an oracle.
"""
from . import active
from collections import Counter
import json
import sys
from pathlib import Path
from .source import sha,scope,check,declaration_types,UNARY,BINARY,unique

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"method"))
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


def allocation(p,s,sd):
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
        facts.append(dict(id=j,kind=kind,value=value,scope=s,semantics="atlas-release",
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
    bd=dict(L=max(1,len(required)),U=u,D=d,Uall=ua,low=low,facts=facts,
            needEdge=True,
            conflict=impossible or low>high or len(roots)>1 or len(targets)>1)
    same(read(sd/"bounds.json"),dict(allocation=a,bounds=bd),"scope and inference")
    return a,bd


def render(definitions,facts):
    # Reconstruct the only allowed text from the gate list. No caller-chosen
    # names, imported files, comments, extra equations, scopes or commands.
    used=Counter(map(abs,facts))
    for v in range(len(definitions)-1,1,-1):
        if used[v]:
            used.update(map(abs,definitions[v][1]))
    atoms={1:"(some Cell)"}
    def resolve(x):
        return atoms[x] if x>0 else "(! "+atoms[-x]+")"
    records,fields=[],[]
    for i,(op,args) in enumerate(definitions[2:],2):
        check(op in ("iff","var","and") and all(0<abs(t)<i for t in args),"gate")
        if not used[i] and op!="var": continue
        key=f"b{i}"
        if op!="var":
            code=" && " if op=="and" else " <=> "
            rhs="("+code.join(resolve(t) for t in args)+")"
            if used[i]<2 and len(rhs)<400:
                atoms[i]=rhs
                continue
            records.append(f"((some {key}) <=> {rhs})")
        atoms[i]=f"(some {key})"
        fields.append(key)
    records+=[resolve(x) for x in facts if x!=1]
    body="\n".join("  "+x for x in records)
    head=", ".join(fields)+": set Cell" if fields else ""
    return "one sig Cell { "+head+" }\nfact {\n"+body+"\n}\nrun {} for 1 Cell, 2 Int\n"


def validate_model(p,a,q,actual,r,sd):
    layout=active.physical(p,a,q)
    m=construct(p,a,layout["w"])
    active.predicate(m,q)
    c=m.c
    keys=list(c.inputs)
    gates=len(c.defs)-2
    ports=sum(key.startswith("port/") for key in keys)
    check(ports==layout["estimatedPorts"] and gates<=active.limits()["GATE_LIMIT"],"capacity")
    labels=sum(key.startswith("label/") for key in keys)
    check(labels==len(p["ops"])*q["m"],"all choices")
    same(layout|dict(gates=gates,inputs=len(keys),portInputs=ports,labels=labels,
                     temporalGates=c.temporal_count,bytes=len(actual)),r["layout"],"physical layout")
    same(read(sd/"goals.json"),dict(levels=m.levels,terms=list(m.terms.values())),"goals")
    expected=render(c.defs,[y for _,y in c.facts])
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
    declared={int(s[1:]) for s in expected.split("{",1)[1].split("}")[0].split(":")[0].replace(","," ").split()}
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
    return m
