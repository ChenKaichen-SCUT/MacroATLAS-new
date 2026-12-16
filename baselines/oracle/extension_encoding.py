"""Explicit topological integer DAG. Uses the oracle's acyclic Until witness expression."""
from dataclasses import replace
import z3
from rq1_exact_smt import ExactEncoding, _or
from extension_spec import Domain, OP, FULL, CMP


def total(terms):
    return z3.Sum([z3.If(x,1,0) for x in terms] + [z3.IntVal(0)])


class Encoding(ExactEncoding):
    def __init__(self, spec, k, n):
        self.spec = spec
        super().__init__(replace(spec.task, b=k), n)

    def _custom(self):
        t, n, s = self.spec, self.size, self.solver
        root = n-1
        K = lambda i, label: self.kind_is(i, OP.get(label, label))
        lit = lambda i: self.kind[i] < self.task.ap
        ids = {key:z3.Int("bind_"+key) for key in sorted(t.names.keys() | t.aps)}
        for j, (key, x) in enumerate(ids.items(),1):
            choices = [z3.And(x==i,K(i,t.names.get(key,key))) for i in range(n)]
            if key not in t.hard:
                choices.append(x == -j)
            s.add(_or(choices))
            if key in t.aps:
                for i in range(n):
                    s.add(z3.Implies(K(i,key),x==i))
        s.add(z3.Distinct(*ids.values()))
        self.ids = ids
        graph = self._descendants()

        def edge(i, j):
            return z3.Or(z3.And(z3.Not(lit(i)),self.left[i]==j),
                         z3.And(self.is_binary(i),self.right[i]==j))

        def hit(a, *rest):
            b = ids[rest[-1]]
            return z3.And(b>=0, _or(z3.And(ids[a]==i, edge(i,b) if len(rest)==1 else
                                          (self.right if rest[0]=="R" else self.left)[i]==b)
                                    for i in range(1,n)))

        def count(op):
            return total(K(i,op) for i in range(n))

        def prop(i):
            return z3.Or(lit(i),*[K(i,o) for o in ("Neg","Imply","And","Or")])

        # Relational image, indexed only by actual earlier objects. The solver's
        # unused integer fields on leaves and unary right ports carry no edges.
        paths = {"":[z3.BoolVal(i==root) for i in range(n)]}
        def image(path):
            if path not in paths:
                before = image(path[:-1])
                right = path[-1]=="r"
                paths[path] = [_or(z3.And(before[i], self.is_binary(i) if right else z3.Not(lit(i)),
                                    (self.right if right else self.left)[i]==j) for i in range(j+1,n))
                               for j in range(n)]
            return paths[path]

        def seeds(domain):
            if domain==Domain.ARG:
                return image("l")
            return [z3.Or(a,b) for a,b in zip(image("ll"),image("lrl"))]

        kinds = {r[0] for r in t.rules}
        for kind,*a in t.rules:
            if kind=="when":
                domain,test,*values=a
                if domain in (Domain.ARG,Domain.HOLES):
                    active = _or(seeds(domain))
                else:
                    active = z3.Not(lit(root)) if domain==Domain.OPS else count(domain.value)>0
                rhs = K(root,values[0]) if test=="root_kind" else CMP[values[1]](count(values[0]),values[2])
                s.add(z3.Implies(active,rhs))
            elif kind=="root_kind":
                s.add(K(root,a[0]))
            elif kind=="root":
                s.add(ids[a[0]]==root)
            elif kind=="reach":
                s.add(ids[a[0]]>=0)
            elif kind=="direct":
                s.add(hit(a[0],a[1].upper(),a[2]))
            elif kind=="below":
                s.add(_or(z3.And(ids[a[1]]==i,ids[a[0]]==j,graph[i][j])
                          for i in range(1,n) for j in range(i)))
            elif kind=="count":
                s.add(CMP[a[1]](count(a[0]),a[2]))
            elif kind=="different":
                for i in range(n):
                    s.add(z3.Implies(self.is_binary(i), self.left[i]!=self.right[i]))
            elif kind in ("tree","tree_ops"):
                for j in range(n-1):
                    ok = total(edge(i,j) for i in range(j+1,n))<=1
                    s.add(z3.Or(lit(j),ok) if kind=="tree_ops" else ok)
            elif kind=="nnf":
                for i in range(1,n):
                    s.add(z3.Implies(K(i,"Neg"),self.choose(self.left,i,[lit(j) for j in range(i)])))
            elif kind in ("global","response"):
                for i,seed in enumerate(seeds(Domain.ARG if kind=="global" else Domain.HOLES)):
                    for j in range(i+1):
                        s.add(z3.Implies(z3.And(seed,graph[i][j]),prop(j)))
            elif kind in ("bool","prop"):
                for i in range(n):
                    s.add(prop(i))
                    if kind=="bool":
                        s.add(z3.Not(K(i,"Imply")))
            elif kind in ("cnf","dnf"):
                above,below = ("Or","And") if kind=="cnf" else ("And","Or")
                for i in range(n):
                    for j in range(i):
                        s.add(z3.Not(z3.And(K(i,above),graph[i][j],K(j,below))))
            elif kind=="disjoint":
                contained = self._contains()
                for i in range(1,n):
                    for a_id in range(t.task.ap):
                        vals = [contained[j][a_id] for j in range(i)]
                        s.add(z3.Not(z3.And(self.is_binary(i),self.choose(self.left,i,vals),
                                            self.choose(self.right,i,vals))))
            elif kind in ("imp","future"):
                path,label = ("l","Imply") if kind=="imp" else ("lr","F")
                for i,exists in enumerate(image(path)):
                    s.add(z3.Implies(exists,K(i,label)))
            elif kind=="body":
                # Invoke the independent historical CNF/DNF weakening encoding and bind its endpoint.
                self._encode_weakening("and12" in kinds)
                if "and12" in kinds:
                    s.add(ids["And0"]==self.weak_and0)
            elif kind not in ("lhs","rhs","and12","rhs_and"):
                raise ValueError(f"uncompiled rule {kind}")
        self.hits = [[hit(*item) for item in g.items] for g in t.goals]
        self.scores = [z3.IntVal(n) if g.kind=="min-size" else count(g.op) if g.op
                       else total(values) for g,values in zip(t.goals,self.hits)]

    def result(self, model):
        raw = self.witness(model)
        labels = [FULL.get(x["label"],x["label"]) for x in raw["nodes"]]
        hits = [[dict(item=dict(source=a[0],target=a[-1],port=a[1] if len(a)==3 else ""),
                      hit=z3.is_true(model.eval(h))) for a,h in zip(g.items,hs)]
                for g,hs in zip(self.spec.goals,self.hits)]
        return dict(counts={k:labels.count(k) for k in sorted(set(labels))},hits=hits,
                    dag=[dict(op=FULL.get(x["label"],x["label"]),
                              args=[x[j] for j in ("left","right") if j in x]) for x in raw["nodes"]],
                    bindings={key:model.eval(i).as_long() for key,i in self.ids.items()
                              if key in self.spec.names and model.eval(i).as_long()>=0},
                    binaryUsed=raw["binaryNodes"], objective=[model.eval(x).as_long() for x in self.scores])
