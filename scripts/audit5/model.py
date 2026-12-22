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
    if sd is None: return a
    from .inference import replay
    saved=read(sd/"bounds.json")
    same(sorted(saved),["allocation","bounds"],"bounds fields")
    same(saved["allocation"],a,"fixed allocation")
    return a,replay(p,a,saved["bounds"],same)


def clauses(c,first=1):
    """P8 inverse specification, signed input order retained."""
    base=first==1
    for j in range(first,len(c.defs)):
        k,x=c.defs[j]
        check(all(type(a) is int and 0<abs(a)<j for a in x),"dependency")
        if j==1:
            check(k=="true" and not x,"constant")
            yield (1,)
        elif k=="and":
            for a in x: yield (-j,a)
            yield (j,*(-i for i in x))
        elif k=="iff":
            a,b=x
            for left,right in ((False,True),(True,False),(True,True),(False,False)):
                yield (j if left==right else -j,a if left else -a,b if right else -b)
        else: check(k=="var" and base and not x and j in c.inputs.values(),"input")
    if base:
        for _,x in c.facts:
            check(0<abs(x)<len(c.defs),"assertion")
            yield (x,)


def encoded(c,first=1):
    lines=[" ".join(map(str,(*cl,0))) for cl in clauses(c,first)]
    header=[" ".join(map(str,c.inputs.values()))] if first==1 else []
    return ("\n".join(header+lines)+"\n").encode(),len(lines)


def validate_model(m,r,cand,assumptions):
    p=m.p
    c=m.c
    ids=r["assignment"]
    if r["status"]=="UNSAT":
        same(ids,[],"negative projection")
        return
    check(all(type(x) is int for x in ids),"assignment literal")
    same([abs(x) for x in ids],list(c.inputs.values()),"coverage")
    inputs=set(ids)
    values={1}
    def bit(x): return (abs(x) in values)==(x>0)
    for j,(op,ins) in enumerate(c.defs[2:],2):
        if (j in inputs if op=="var" else all(map(bit,ins)) if op=="and" else bit(ins[0])==bit(ins[1])):
            values.add(j)
    check(all(map(bit,assumptions)) and all(any(map(bit,row)) for row in clauses(c)),"current formula")
    direct=[[z["priority"],z["direction"],sum(map(bit,z["bits"]))] for z in m.terms.values()]
    same(direct,cand["values"]["components"],"all contributions")
    g=cand["witness"]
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
