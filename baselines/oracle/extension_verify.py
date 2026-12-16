"""Independent concrete recomputation for certificates from any of the four backends."""
from collections import Counter
from dataclasses import replace

from rq1_exact_smt import evaluate_witness, BINARY
from extension_spec import Domain, OP, CMP


def verify(spec, k, result, *, structural_only=False):
    dag, names = result["dag"], result["bindings"]
    if not isinstance(dag,list) or not dag or not isinstance(names,dict):
        return False
    nodes, below, parents = [], [], [set() for _ in dag]
    if any(not isinstance(row,dict) or not isinstance(row.get("op"),str) or "args" not in row for row in dag):
        return False
    labels = [row["op"] for row in dag]
    if not set(labels)<=set(OP)|spec.aps:
        return False
    args = [row["args"] for row in dag]
    for i,(label,children) in enumerate(zip(labels,args)):
        if not isinstance(children,list) or len(children)>2 or any(type(c) is not int or not 0<=c<i for c in children):
            return False
        item = dict(id=i,label=OP.get(label,label))
        item.update(zip(("left","right"),children))
        nodes.append(item)
        below.append(set())
        for child in children:
            parents[child].add(i)
            below[i].update(below[child] | {child})
    root = len(dag)-1
    witness = dict(nodes=nodes,binaryNodes=result.get("binaryUsed",sum(n["label"] in BINARY for n in nodes)))
    plain = replace(spec.task,b=k,category="plain",custom="")
    if structural_only:
        plain = replace(plain,positive=(),negative=())
    if not evaluate_witness(plain,witness):
        return False
    if not spec.hard.keys() <= names.keys() <= spec.names.keys():
        return False
    if len(set(names.values()))!=len(names) or any(type(i) is not int or not 0<=i<=root or
                                                  labels[i]!=spec.names[s] for s,i in names.items()):
        return False
    ids = {**names, **{s:i for i,s in enumerate(labels) if s in spec.aps}}
    counts = Counter(labels)
    if "counts" in result and Counter(result["counts"])!=counts:
        return False

    def child(i,port):
        return args[i][port] if i is not None and len(args[i])>port else None

    def label(i):
        return None if i is None else labels[i]

    def boolean(tree):
        return tree is None or all(labels[d] in spec.aps | {"Neg","And","Or","Imply"} for d in {tree}|below[tree])

    left = child(root,0)
    seeds = (child(left,0), child(child(left,1),0))
    for kind,*a in spec.rules:
        if kind=="when":
            domain,kind,*a=a
            if domain==Domain.OPS:
                if not any(label in OP for label in labels):
                    continue
            elif domain==Domain.ARG:
                if left is None:
                    continue
            elif domain==Domain.HOLES:
                if all(j is None for j in seeds):
                    continue
            elif counts[domain.value]==0:
                continue
        if kind == "root":
            ok = ids.get(a[0])==root
        elif kind == "root_kind":
            ok = labels[root]==a[0]
        elif kind == "reach":
            ok = a[0] in ids
        elif kind == "below":
            ok = ids.get(a[0]) in below[ids[a[1]]]
        elif kind == "direct":
            ok = a[2] in ids and child(ids[a[0]],int(a[1]=="r"))==ids[a[2]]
        elif kind == "count":
            ok = CMP[a[1]](counts[a[0]],a[2])
        elif kind == "different":
            ok = all(len(set(row))==len(row) for row in args)
        elif kind in ("tree","tree_ops"):
            ok = all(len(row)<=1 or kind=="tree_ops" and labels[i] in spec.aps for i,row in enumerate(parents))
        elif kind == "nnf":
            ok = all(op!="Neg" or labels[args[i][0]] in spec.aps for i,op in enumerate(labels))
        elif kind == "disjoint":
            ok = all(not ((below[x]|{x}) & (below[y]|{y})) for x,y in (row for row in args if len(row)==2))
        elif kind in ("prop","bool","global"):
            ok = boolean(child(root,0) if kind=="global" else root) and (kind!="bool" or "Imply" not in labels)
        elif kind in ("cnf","dnf"):
            outer,inner = ("Or","And") if kind=="cnf" else ("And","Or")
            ok = not any(outer==op and any(labels[j]==inner for j in below[i]) for i,op in enumerate(labels))
        elif kind=="imp":
            ok = label(left) in (None,"Imply")
        elif kind=="future":
            ok = label(child(left,1)) in (None,"F")
        elif kind=="response":
            ok = all(boolean(j) for j in seeds)
        elif kind=="body":
            consequent = "and12" in {r[0] for r in spec.rules}
            weak = replace(plain,category="weakening_b3" if consequent else "weakening_b2")
            ok = evaluate_witness(weak,dict(witness,namedNodes={"And0":ids["And0"]} if consequent else {}))
        elif kind in ("lhs","rhs","rhs_and","and12"):
            continue  # evaluated by the complete historical weakening interpreter
        else:
            raise ValueError(kind)
        if not ok:
            return False

    def hit(item):
        u, v = ids.get(item[0]), ids.get(item[-1])
        return u is not None and v is not None and (v in args[u] if len(item)==2 else child(u,int(item[1]=="R"))==v)

    vec = [len(nodes) if g.kind=="min-size" else counts[g.op] if g.op else sum(map(hit,g.items)) for g in spec.goals]
    if "hits" in result:
        items = [[dict(item=dict(source=a[0],target=a[-1],port=a[1] if len(a)==3 else ""),hit=hit(a))
                  for a in g.items] for g in spec.goals]
        if items!=result["hits"]:
            return False
    return result["objective"]==vec
