"""Checked finite decision schema. P02, P03, P09 and P10."""
from functools import lru_cache
from .gates import Circuit
from .relations import Program,rel
from .domain import normalize
from .frontend import UNARY,BINARY


def skeleton(c,p,a):
    n=p["n"]
    fixed={f"x{i}":{(i,):1} for i in range(n)}
    fixed.update({o:{} for o in p["ops"]})
    fixed.update(Literal={(i,):1 for i in range(n)},DAGNode={(i,):1 for i in range(n)},l={},r={})
    return fixed


def bind(c,p,a,v,physical=None):
    n,B=p["n"],a["effective"] if physical is None else physical
    if a["impossible"]: c.add("inconsistent hierarchy",-1)
    for op in p["ops"]:
        c.add("capacity/"+op,-c.at_least(v[op].values(),a["signatures"][op]["cap"]+1))
    v["root"]={(i,):c.variable(f"root/{i}") for i in range(B)}
    c.unique("root",v["root"].values())
    for k,value in v["root"].items():
        c.add(f"root/active/{k[0]}",c.any((-value,v["DAGNode"].get(k,-1))))
    pool = {}
    names = {k:t for k,t in a["types"].items() if k==a["aliases"][k]}|p["optional"]
    for name,ty in names.items():
        v[name]={(i,):c.variable(f"identity/{name}/{i}") for i in range(n,B)}
        c.unique("bind/"+name,v[name].values(),None if name in p["optional"] else 1)
        for k,value in v[name].items():
            pool.setdefault(k,[]).append(value)
            c.add(f"type/{name}/{k[0]}",c.any((-value,v[ty].get(k,-1))))
    for k,values in pool.items():
        c.unique("injection/"+str(k[0]),values,None)
    for name,base in a["aliases"].items():
        v[name]=v[base]


def operation(c,op,l,r,j):
    h=len(l)
    suc=list(range(1,h))+[j]
    if op=="X": return [l[i] for i in suc]
    if op=="Neg": return [-b for b in l]
    if op in ("F","G","Until"):
        table=[]
        for i in range(h):
            # Witness sum over each first visit, with its entire left prefix.
            orbit=list(range(i,h))+list(range(j,i))
            if op=="Until":
                table.append(c.any(c.all([r[y]]+[l[z] for z in orbit[:k]]) for k,y in enumerate(orbit)))
            else:
                table.append((c.all if op=="G" else c.any)(l[y] for y in orbit))
        return table
    if op=="And": return [c.all(pair) for pair in zip(l,r)]
    if op=="Or": return [c.any(pair) for pair in zip(l,r)]
    if op!="Imply": raise ValueError(op)
    return [c.any((-x,y)) for x,y in zip(l,r)]


@lru_cache(maxsize=512)
def action_kind(word):
    """Five Boolean suffix tests or their complements, selected on all eight types."""
    from .blocks import reachable_types,profile_action
    types=reachable_types([(4,2)])
    table=profile_action(word,types)
    for i,col in enumerate(zip(*[(b,int(s>=2),int(s==2),int(k>=2),int(k==2))
                                 for b,s,k in types])):
        if table==col: return i,False
        if table==tuple(1-v for v in col): return i,True
    raise ValueError("unrepresented temporal profile")


def closed_time(c,word,child,j):
    """Compile to signed circuit literals. j is the first loop position."""
    kind,invert=action_kind(tuple(word))
    if kind==0:
        values=child
    else:
        fold=c.any if kind in (1,3) else c.all
        ring=fold(child[j:])
        values=[ring]*len(child)
        if kind in (1,2):
            # Identical literal ids in a suffix are idempotent. Sharing by
            # current truth value would be unsound for symbolic children.
            seen=set(child[j:])
            for t in range(j-1,-1,-1):
                literal=child[t]
                values[t]=values[t+1] if literal in seen else fold((literal,values[t+1]))
                seen.add(literal)
    return [-v for v in values] if invert else values


def temporal(c,p,a,v,blocks=None,profile=False,physical=None):
    c.profile_count=0
    before=len(c.defs)
    for sample,(sign,j,rows) in enumerate(normalize(p["traces"])):
        ticks=range(len(rows))
        result=[[1 if s[i]=="1" else -1 for s in rows] for i in range(p["n"])]
        for i in range(p["n"],a["effective"] if physical is None else physical):
            def child(side,src):
                return [c.any(c.all((v[side].get((src,k),-1),result[k][h])) for k in range(src)) for h in ticks]
            choices=[]
            if blocks is not None:
                for key,word,sym,start in blocks[i]:
                    left=child("l",start)
                    if len(word)==1 and word[0] in BINARY:
                        values=operation(c,word[0],left,child("r",start),j)
                    elif profile and "X" not in p["ops"]:
                        c.profile_count+=1
                        values=closed_time(c,word,left,j)
                    else:
                        values=left
                        for op in reversed(word):
                            values=operation(c,op,values,[],j)
                    choices.append((sym,values))
            else:
                left,right=child("l",i),child("r",i)
                choices=[(v[o].get((i,),-1),operation(c,o,left,right,j)) for o in p["ops"]]
            result.append([c.any(c.all((tag,vals[h])) for tag,vals in choices) for h in ticks])
        hit=c.any(c.all((select,result[u][0])) for (u,),select in v["root"].items())
        c.add("sample/"+str(sample),hit if sign else -hit)


    c.temporal_count=len(c.defs)-before


def construct(p,a,options,plan,catalog,checkpoint=None,gate_limit=None,physical=None):
    engine=options["engine"]
    if physical is not None and (engine!="macro" or not p["n"]<=physical<=a["effective"]):
        raise ValueError("physical width")
    c=Circuit(checkpoint,gate_limit)
    v=skeleton(c,p,a)
    blocks=None
    if engine=="smt":
        from release_smt import adjacency, equations
        adjacency(c,p,a,v)
    elif engine=="atlas-b":
        from released import explicit
        explicit(c,p,a,v)
    elif engine=="macro":
        from .blocks import tile
        blocks=tile(c,p,a,v,plan,catalog,physical)
    else:
        raise ValueError(engine)
    bind(c,p,a,v,physical)
    program=Program(c,p,v,options["semantics"],not options["findAny"])
    if engine=="smt":
        equations(c,p,a,v,program.plus)
    else:
        if engine=="macro":
            from .blocks import protect
            protect(c,p,a,v,program,blocks,plan,catalog)
        temporal(c,p,a,v,blocks,options.get("timeCircuit")=="profile",physical)
    return program


def recover(program,a,selected):
    c,p,v = program.c,program.p,program.v
    bit = c.evaluate(selected)
    def indices(rel):
        return [i for (i,),x in rel.items() if bit(x)]
    active=indices(v["DAGNode"])
    if sorted(active)!=list(range(len(active))):
        raise ValueError("sparse slots")
    labels={i:o for o in p["ops"] for i in indices(v[o])}
    nodes=[]
    for i in range(len(active)):
        args=[dst for side in "lr" for (src,dst),b in v[side].items() if src==i and bit(b)]
        nodes.append([labels.get(i,f"x{i}"),args])
    names={k:next(iter(indices(v[k])),None) for k in a["types"]|p["optional"]}
    return dict(nodes=nodes,root=indices(v["root"])[0],names=names),program.measures(bit)
