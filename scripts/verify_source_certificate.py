#!/usr/bin/env python3
"""L4 source checker. Copy this one file and run with python -I -B.
Uses only the standard library. Neither producer modules nor expected results
are available to the parser, model interpreter or finite optimization oracle.
"""
import argparse
import collections
import hashlib
import itertools
import json
import operator
from pathlib import Path
import sys

# The detached L4 reader establishes source truth independently. When run
# from a built checkout also attribute all commands to the closed templates.
_schema = None
if (Path(__file__).resolve().parent/"audit5/legacy.py").is_file():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from audit5 import legacy as _schema
import re


class Reject(ValueError):
    pass


def need(x, reason, *detail):
    if not x:
        raise Reject(reason + " " + str(detail)[:380])


def unique(seq):
    obj = dict(seq)
    need(len(obj) == len(seq), "duplicate JSON field")
    return obj


def read(path):
    return json.loads(path.read_bytes().decode(), object_pairs_hook=unique)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def same(a, b, name):
    need(json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True), name, a, b)


def integer(x):
    return type(x) is int


U = ("Neg", "X", "F", "G")
D = ("And", "Or", "Imply", "Until")
OPS = dict(zip(("!", "X", "F", "G", "&", "|", "->", "U"), U+D))
CMP = dict(zip(("=", "<", "<=", ">", ">="), (operator.eq, operator.lt, operator.le, operator.gt, operator.ge)))
BASE = ("DAGNode", "Literal", "RootClosure")
GB, RH = "GlobalBody", "ResponseHoles"
DOM = {"DAGNode-Literal":"NonLiteral", "root.*(l+r)":"RootClosure",
       "childrenAndSelfOf[root.l]":GB,
       "childrenAndSelfOf[root.l.l]+childrenAndSelfOf[root.l.r.l]":RH}
CLOSED = ("root_kind", "count")
VAR = r"[A-Za-z_]\w*"
PUNCT = re.compile(VAR + r"|[0-9]+|&&|->|[<>]=|\S", re.ASCII)


def scan(s):
    i = 0
    while i < len(s):
        if s[i].isspace():
            i += 1
        elif s.startswith(("//", "--"), i):
            i = s.find("\n", i)
            if i < 0:
                break
        elif s.startswith("/*", i):
            i = s.find("*/", i+2)
            need(i >= 0, "unclosed comment")
            i += 2
        else:
            m = PUNCT.match(s, i)
            need(m, "lexical error", i)
            yield (m[0], i, m.end())
            i = m.end()


def capped(s, B):
    num = s.lstrip("0") or "0"
    return min(B+1, int(num)) if len(num) <= 10 else B+1


def trace(payload):
    fields = payload.decode().split("---", 5)
    need(len(fields) >= 4, "fields")
    samples, n = [], None
    for positive, lines in zip((True, False), fields):
        for line in lines.splitlines():
            if not line.strip():
                continue
            states, sep, suffix = line.strip().partition("::")
            need(re.fullmatch(r"\s*[0-9]*\s*(?:\[[^]]*\])?\s*",suffix),"loop annotations")
            suffix = suffix.split("[")[0].strip()
            need(not suffix or re.fullmatch("[0-9]+", suffix), "loop integer")
            j = int(suffix or "0")
            rows = []
            for state in states.split(";"):
                values = [bit.strip() for bit in state.split(",")]
                n = n or len(values)
                need(set(values) <= {"0", "1"}, "bit row")
                rows.append(tuple(v == "1" for v in values[:n]) + (False,)*max(0,n-len(values)))
            need(j <= len(rows), "loop out of range")
            samples.append((positive, min(j,len(rows)-1), rows))
    alphabet = [w.strip() for w in fields[2].split(",")]
    need(n and len(set(alphabet)) == len(alphabet) and set(alphabet) <= set(OPS)|{"prop"}, "alphabet")
    raw = fields[3].strip()
    need(re.fullmatch(r"\[[0-9]+\]|[0-9]+", raw), "B format")
    if raw.startswith("["):
        q = int(raw[1:-1])
    else:
        need(int(raw) < 32, "depth")
        q = (1 << int(raw))-1
    s = fields[5].strip() if len(fields) == 6 else ""
    base = len(payload)-len(fields[5].lstrip().encode()) if len(fields) == 6 else len(payload)
    return n+q, [f"x{i}" for i in range(n)], sorted(OPS[a] for a in alphabet if a in OPS), samples, s, base


class Source:
    """Independent recursive descent. Forest nodes are half-open token intervals.
    An atom records its own token id and the id of its lexical binder.
    """
    def __init__(self, request, payload=None):
        o = read(request)
        need(type(o) is dict and {"schema","trace","B"} <= o.keys() <=
             {"schema","trace","B","optional","objectives"}, "envelope")
        need(integer(o["schema"]) and o["schema"] == 1 and integer(o["B"]) and
             0 < o["B"] < 2**31 and type(o["trace"]) is str, "schema")
        if payload is None:
            payload = (request.parent/o["trace"]).read_bytes()
        # Direct CLI routes are trace-only. Keep the authoritative source
        # rather than expecting a request sidecar from every frontend.
        self.original = request.read_bytes(), payload
        self.request, self.trace = map(sha, self.original)
        self.B, self.ap, self.ops, self.samples, self.text, base = trace(payload)
        need(o["B"] == self.B, "bound disagreement")
        self.hi = self.B-1 if set(D) & set(self.ops) else 0
        self.tokens = list(scan(self.text))
        self.words = [x for x,_,_ in self.tokens]
        self.spans = []
        for _, a, b in self.tokens:
            self.spans.append([base+len(self.text[:a].encode()), base+len(self.text[:b].encode()),
                               a, b, len(self.text[:a].encode("utf-16-le"))//2,
                               len(self.text[:b].encode("utf-16-le"))//2])
        self.i, self.atoms, self.forest, self.decl = 0, [], [], {}
        self.hard, self.optional, self.repair = {}, {}, None
        while self.i < len(self.words):
            start = self.i
            if self.take("one sig"):
                name = self.name()
                self.eat("extends")
                label = self.name()
                self.declare(name, label, self.hard)
                self.eat("{}")
                self.decl[name] = start
                if self.take("{ l = Imply0 }"):
                    need(name == "G0", "signature link")
                    self.atoms.append([start,"link",None])
                self.node(start, "decl")
            else:
                self.eat("fact {")
                need(self.peek() != "}", "empty fact")
                while self.peek() != "}":
                    self.expression()
                self.eat("}")
                self.node(start, "block")
        self.forest.sort()
        self.validate(o)

    def peek(self):
        return self.words[self.i] if self.i < len(self.words) else ""

    def take(self, spelling):
        parts = PUNCT.findall(spelling)
        if self.words[self.i:self.i+len(parts)] == parts:
            self.i += len(parts)
            return True
        return False

    def eat(self, spelling):
        need(self.take(spelling), "expected tokens", spelling, self.i)

    def name(self):
        token = self.peek()
        need(re.fullmatch(VAR, token, re.ASCII), "identifier", self.i)
        self.i += 1
        return token

    def declare(self, name, label, target):
        need(label in self.ops and name not in self.hard and name not in self.optional and
             re.fullmatch(label+r"[0-9]+", name), "identity", name, label)
        target[name] = label

    def node(self, start, kind, binder=None, domain=None):
        self.forest.append([start, self.i, kind, binder, domain])

    def expression(self, env=None):
        start = self.i
        disj = self.primary(env)
        more = False
        while self.peek() in ("and", "&&"):
            self.i += 1
            more = True
            need(not self.primary(env) and not disj, "ungrouped disjunction")
        if more:
            self.node(start, "and")

    def binder(self):
        v = self.name()
        need(v not in "abstract all and assert as but check disjoint disj else enum exactly exhaustive exh expect extends soft fact for fun iden iff implies Int int in let lone module none not no softno one open or partition part pred private run seq set sig some maxsome minsome String sum this univ true false".split(),"reserved")
        need(v not in U+D+("Literal","DAGNode","root","childrenOf","childrenAndSelfOf","l","r","subDAG"), "capture")
        self.eat(":")
        return v

    def weak(self, v, binder):
        start = self.i
        self.eat("{")
        for domain, body in [(f"childrenOf[{v}]", "@ in (Literal+And+Or+Neg)"),
                             (f"childrenOf[{v}]&Neg", "@.l in Literal"),
                             (f"childrenAndSelfOf[{v}.l]&Or", "no childrenOf[@]&And"),
                             (f"childrenAndSelfOf[{v}.r]&And", "no childrenOf[@]&Or")]:
            inner = self.i
            self.eat("all")
            w = self.binder()
            need(w != v, "weak capture")
            self.eat(domain + " | " + body.replace("@",w))
            self.node(inner, "dependent", binder)
        self.eat("}")
        self.node(start,"body",binder,"Imply")
        self.atoms.append([start,"body","Imply"])

    def primary(self, env):
        i = self.i
        if self.take("all"):
            need(env is None, "nesting")
            v = self.binder()
            j = self.i
            while self.peek() and self.peek() not in ("|","{","}"):
                self.i += 1
            spelling = "".join(self.words[j:self.i])
            domain = DOM.get(spelling, spelling)
            need(domain in BASE[:2]+tuple(self.ops) or spelling in DOM, "domain", spelling)
            if spelling in DOM:
                exact = {"NonLiteral":"DAGNode - Literal","RootClosure":"root.*(l+r)",
                         GB:"childrenAndSelfOf[root.l]",RH:"childrenAndSelfOf[root.l.l]+childrenAndSelfOf[root.l.r.l]"}
                need(self.words[j:self.i] == PUNCT.findall(exact[domain]), "domain tokens")
            else:
                need(self.i == j+1, "domain tokens")
            if domain == "Imply" and self.peek() == "{":
                self.weak(v, i)
            else:
                self.eat("|")
                self.expression((v,domain,i))
            self.node(i,"forall",i,domain)
            return False
        v,d,binder = env or ("",None,None)
        def emit(kind, *args):
            self.atoms.append([i,kind,d,*args])
            self.node(i,"atom",binder,d)
            return kind in ("lhs","rhs","rhs_and")
        if env:
            patterns = [
                (("NonLiteral","DAGNode"), f"lone {v}.~(l+r)", "tree_ops" if d=="NonLiteral" else "tree"),
                (("RootClosure",),f"({v}.l.*(l+r) & {v}.r.*(l+r) & Literal) = none","disjoint"),
                (("DAGNode",GB,RH),f"{v} in (Literal+Neg+And+Or+Imply)",{GB:"global",RH:"response"}.get(d,"prop")),
                (("DAGNode",),f"{v} in (Literal+Neg+And+Or)","bool"),
                (("Neg",),f"{v}.l in Literal","nnf"),
                (("Or",),f"no childrenOf[{v}] & And","cnf"),
                (("And",),f"no childrenOf[{v}] & Or","dnf")]
            for allowed, pattern, kind in patterns:
                if d in allowed and self.take(pattern):
                    return emit(kind)
        if not env and self.take("(And0->x1+And0->x2) in subDAG[Imply0.r]"):
            return emit("and12")
        if self.take("("):
            self.expression(env)
            self.eat(")")
            self.node(i,"group")
            return False
        if self.take("root in"):
            return emit("root_kind", self.name())
        if self.take("#("):
            op = self.name()
            self.eat("& childrenAndSelfOf[root])")
            cmp = self.peek()
            self.i += 1
            n = self.peek()
            need(cmp in CMP and re.fullmatch("[0-9]+",n), "comparison")
            self.i += 1
            return emit("count", op,cmp,capped(n,self.B))
        need(not env, "unsupported bound predicate", i)
        for side,target,op,kind in (("l","x0","And","lhs"),("r","x1","Or","rhs"),("r","And0","Or","rhs_and")):
            p = "Imply0."+side
            if self.take(f"{p}={target} or ({p} in {op} and {p}.l={target})"):
                return emit(kind)
        if self.take("maxsome[2] subDAG[root] & ("):
            need(self.repair is None, "two repair sets")
            self.repair = []
            while True:
                u = self.name()
                self.eat("->")
                self.repair.append([u,self.name()])
                if not self.take("+"):
                    break
            self.eat(")")
            return emit("old")
        if self.take("no l & r"):
            return emit("different")
        if self.take("root.l.r in F"):
            return emit("future")
        if self.take("root.l in Imply"):
            return emit("imp")
        if self.take("root ="):
            return emit("root", self.name())
        name = self.name()
        if self.take("in childrenAndSelfOf[root]") or self.take("in root.*(l+r)"):
            return emit("reach",name)
        if self.take("in childrenOf["):
            parent = self.name()
            self.eat("]")
            return emit("below",name,parent)
        self.eat(".")
        role = self.name()
        self.eat("=")
        return emit("direct",name,role,self.name())

    def validate(self, o):
        self.by_id = {a[0]:a for a in self.atoms}
        kinds = set(a[1] for a in self.atoms)
        self.domains = {a[2] for a in self.atoms}
        for start,end,k,b,d in self.forest:
            if k in {"atom","body"}:
                for w in self.words[start:end]:
                    if b is not None and w==self.words[b+1]:
                        continue
                    if w in U+D:
                        need(w in self.ops, "disabled label",w)
                    if re.fullmatch("x[0-9]+",w):
                        need(w in self.ap, "undeclared AP")
        roots = {a[3] for a in self.atoms if a[1]=="root_kind" and a[2] in BASE+(None,)}
        roots.update(self.hard.get(t[3]) for t in self.atoms if t[1]=="root" and t[2] is None)
        if kinds & {"imp","future"}:
            need({"imp","future"}<=kinds and (RH in self.domains or "G" in roots), "shape")
        if kinds & {"bool","cnf","dnf"}:
            need({"nnf","bool"}<=kinds and kinds & {"cnf","dnf"}, "normal form")
        weak = kinds & {"link","lhs","rhs","rhs_and","and12","body"}
        if weak:
            need(weak-{"link","lhs","body"} in ({"rhs"},{"rhs_and","and12"}) and
                 {"link","lhs","body"}<=weak and any(a[1:]==["root",None,"G0"] for a in self.atoms),
                 "weakening")
        self.adapter = "ordinary"
        pairs = {tuple(row) for row in self.repair or []}
        if "And" in roots and {"tree_ops","different"}<=kinds:
            if pairs == {("And0","G0"),("G0","Neg0"),("Neg0","x2"),("And0","F0"),("F0","x0")}:
                self.adapter = "RA"
            if pairs == {("And0","F0"),("F0","x0"),("And0","F1"),("F1","x1")} and "nnf" in kinds:
                self.adapter = "RR"
            if self.adapter != "ordinary":
                for key in {a for a,b in pairs}:
                    need(key in self.hard, "Robot source")
                    self.optional[key] = self.hard.pop(key)
        need(type(o.get("optional",{})) is dict, "optional")
        for a,l in o.get("optional",{}).items():
            self.declare(a,l,self.optional)
        self.names = self.hard | self.optional
        self.edges, self.seeds = [], []
        for i,k,d,*a in self.atoms:
            if k in CLOSED:
                need(a[0] in self.ops, "test signature")
            if k in ("root","reach"):
                self.seeds.append((i,a[0]))
            if k=="direct":
                need(a[1]=="l" or a[1]=="r" and self.hard.get(a[0]) in D, "hard port")
                self.edges.append((i,a[0],a[2]))
            if k=="below":
                self.edges.append((i,a[1],a[0]))
            if k=="link":
                self.edges.append((i,"G0","Imply0"))
            if k=="and12":
                self.edges.append((i,"Imply0","And0"))
        reach = {a for _,a in self.seeds}
        refs = self.hard.keys() | set(self.ap)
        need(reach<=refs and all(a in self.hard and b in refs for _,a,b in self.edges), "hard references")
        for _ in range(len(self.edges)):
            reach |= {b for _,a,b in self.edges if a in reach}
        need(self.hard.keys()<=reach, "unreachable name")
        self.required = sorted(reach & set(self.ap))
        defaults = [{"kind":"min-size"}]
        if self.repair:
            need("objectives" not in o, "mixed objectives")
            defaults.insert(0,{"kind":"retain-pairs","items":self.repair})
        goals = o.get("objectives",defaults)
        need(type(goals) is list and goals, "goal list")
        self.goals = []
        for i,g in enumerate(goals):
            need(type(g) is dict and type(g.get("kind")) is str, "goal")
            k = g["kind"]
            items, op = [], ""
            if k=="min-size":
                need(i == len(goals)-1 and len(g)==1, "size position")
            elif k in ("min-count","max-count"):
                op = g.get("op")
                need(len(g)==2 and op in self.ops, "goal sort")
            else:
                need(k in ("retain-pairs","retain-ports") and len(g)==2 and type(g.get("items")) is list, "repair goal")
                port = k=="retain-ports"
                seen = {}
                for row in g["items"]:
                    need(type(row) is list and len(row)==2+port and all(type(x) is str for x in row), "item")
                    a,b = row[0],row[-1]
                    need(a in self.names and (b in self.names or b in self.ap), "endpoints")
                    if port:
                        need(row[1] in (("L","R") if self.names[a] in D else ("C",))
                             and seen.setdefault((a,row[1]),b)==b, "port collision")
                    if row not in items:
                        items.append(row)
            self.goals.append(dict(kind=k,op=op,items=items))
        need(self.goals[-1]["kind"]=="min-size", "final cost")
        self.maximize = [g["kind"].startswith(("retain","max")) for g in self.goals]

    def key(self, vector):
        return tuple(-x if up else x for x,up in zip(vector,self.maximize,strict=True))

    def evaluate(self, graph, binding):
        """Return structural truth, sample truth, complete vector and actual k."""
        n = len(graph)
        need(n > 0, "empty graph")
        ops, children, parents, cl, ids = [], [], [set() for _ in graph], [], {}
        for i,row in enumerate(graph):
            op,*args = row
            need(op in self.ap+self.ops and len(args)==(2 if op in D else int(op in U)), "graph type",row)
            need(all(integer(j) and 0<=j<i for j in args), "topology")
            if op in self.ap:
                need(op not in ids, "AP duplicate")
                ids[op] = i
            for j in args:
                parents[j].add(i)
            cl.append({i}.union(*(cl[j] for j in args)))
            ops.append(op)
            children.append(args)
        need(len(cl[-1])==n, "root reachability")
        need(set(binding)<=self.names.keys() and len(set(binding.values()))==len(binding) and
             all(integer(j) and 0<=j<n and ops[j]==self.names[k] for k,j in binding.items()), "injection")
        ids.update(binding)
        r = n-1
        def at(x, path):
            for ch in path:
                if x is None or len(children[x]) <= (ch=="r"):
                    return None
                x = children[x][int(ch=="r")]
            return x
        def sub(x):
            return set() if x is None else cl[x]
        def lab(x):
            return ops[x] if x is not None else None
        def domain(d):
            if d=="NonLiteral":
                return {v for v in cl[r] if ops[v] in U+D}
            if d=="Literal":
                return {v for v in cl[r] if ops[v] in self.ap}
            if d in (None,"DAGNode","RootClosure"):
                return cl[r]
            if d==GB:
                return sub(at(r,"l"))
            if d==RH:
                return sub(at(r,"ll")) | sub(at(r,"lrl"))
            return {v for v in cl[r] if ops[v]==d}
        def prop(v):
            return ops[v] in self.ap or ops[v] in ("Neg","And","Or","Imply")
        def edge(u,v,h=None):
            x,y = ids.get(u),ids.get(v)
            return x is not None and y is not None and (
                y in children[x] if h is None else at(x,"r" if h in ("R","r") else "l")==y)
        def test(kind,a,v):
            if kind=="count":
                return CMP[a[1]](ops.count(a[0]),a[2])
            if kind=="root_kind":
                return ops[r]==a[0]
            if kind=="root":
                return ids.get(a[0])==r
            if kind=="reach":
                return a[0] in ids
            if kind=="direct":
                return edge(a[0],a[2],a[1])
            if kind=="below":
                return ids.get(a[0]) in sub(ids.get(a[1]))-{ids.get(a[1])}
            if kind=="different":
                return len(children[v])<2 or children[v][0]!=children[v][1]
            if kind in ("tree","tree_ops"):
                return len(parents[v])<=1
            if kind=="disjoint":
                return not (sub(at(v,"l")) & sub(at(v,"r")) & domain("Literal"))
            if kind in ("prop","global","response","bool"):
                return prop(v) and (kind!="bool" or ops[v]!="Imply")
            if kind=="nnf":
                return lab(at(v,"l")) in self.ap
            if kind in ("cnf","dnf"):
                return all(ops[q]!=("And" if kind=="cnf" else "Or") for q in cl[v]-{v})
            if kind in ("imp","future"):
                return lab(at(r,"l" if kind=="imp" else "lr")) in (None,"Imply" if kind=="imp" else "F")
            if kind=="link":
                return edge("G0","Imply0","l")
            if kind=="body":
                return all(prop(q) and ops[q]!="Imply" and (ops[q]!="Neg" or test("nnf",[],q))
                           for q in cl[v]-{v}) and all(test("cnf",[],q) for q in sub(at(v,"l")) if ops[q]=="Or") and all(
                           test("dnf",[],q) for q in sub(at(v,"r")) if ops[q]=="And")
            if kind in ("lhs","rhs","rhs_and"):
                b = at(ids.get("Imply0"),"l" if kind=="lhs" else "r")
                target = ids.get({"lhs":"x0","rhs":"x1","rhs_and":"And0"}[kind])
                return target is not None and (b==target or
                      (lab(b)==("And" if kind=="lhs" else "Or") and at(b,"l")==target))
            if kind=="and12":
                return ids.get("And0") in sub(at(ids.get("Imply0"),"r")) and edge("And0","x1") and edge("And0","x2")
            need(kind=="old","unknown source test",kind)
            return True
        structure = self.hard.keys()<=binding.keys() and all(test(k,a,v)
                      for _,k,d,*a in self.atoms for v in domain(d))
        vector = [n if g["kind"]=="min-size" else ops.count(g["op"]) if g["op"] else
                  sum(edge(row[0],row[-1],row[1] if len(row)==3 else None) for row in g["items"]) for g in self.goals]
        def sample(sign,j,states):
            h = len(states)
            pos = range(h)
            future = [list(range(i,h))+list(range(j,i)) for i in pos]
            val = []
            for op,arg in zip(ops,children):
                def value(i):
                    if not arg:
                        return states[i][int(op[1:])]
                    a = val[arg[0]]
                    if op=="Neg":
                        return not a[i]
                    if op=="X":
                        return a[i+1 if i+1<h else j]
                    if op in ("F","G"):
                        return (any if op=="F" else all)(a[p] for p in future[i])
                    b = val[arg[1]]
                    if op=="Until":
                        for p in future[i]:
                            if b[p]:
                                return True
                            if not a[p]:
                                return False
                        return False
                    return {"And":a[i] and b[i],"Or":a[i] or b[i],"Imply":not a[i] or b[i]}[op]
                val.append([value(i) for i in pos])
            return val[-1][0]==sign
        return structure, all(sample(*t) for t in self.samples), vector, sum(o in D for o in ops)

    def enumerate(self):
        """Enumerate every topological numbering with its actual sorted leaf subset."""
        def grow(graph):
            if {j for _,*args in graph for j in args}==set(range(len(graph)-1)):
                choices = [[i for i,row in enumerate(graph) if row[0]==op] + ([None] if key in self.optional else [])
                           for key,op in self.names.items()]
                for values in itertools.product(*choices):
                    binding = {k:v for k,v in zip(self.names,values) if v is not None}
                    if len(set(binding.values()))==len(binding):
                        yield graph,binding,self.evaluate(graph,binding)
            if len(graph)<self.B:
                for op in self.ops:
                    for children in itertools.product(range(len(graph)),repeat=1+(op in D)):
                        yield from grow(graph+[[op,*children]])
        for n in range(1,min(len(self.ap),self.B)+1):
            for leaves in itertools.combinations(self.ap,n):
                yield from grow([[v] for v in leaves])

    def optimum(self, candidates, b):
        return min((v for g,n,(s,t,v,k) in candidates if s and t and k<=b),key=self.key,default=None)


def history(src, folder):
    result = read(folder/"result.json")
    need(src.trace==sha((folder/"input.trace").read_bytes()) and src.request==sha((folder/"request.json").read_bytes()),"historical bytes")
    candidates = list(src.enumerate())
    best = src.optimum(candidates,src.hi)
    need(result["status"] in ("OPTIMAL","UNSAT") and result.get("objective")!=best,"no refutation")
    g,n,y = next((g,n,y) for g,n,y in candidates if y[0] and y[1] and y[2]==best)
    err = [a for a in src.atoms if a[1] in CLOSED and a[2] not in BASE+(None,)]
    need(err,"missing guarded source")
    return dict(refuted=True,original=result["status"],reported=result["objective"],minimum=best,
                countermodel=g,bindings=n,graphJudgment=y,conditional=err,assignments=len(candidates))

def closure(s, steps):
    """Validate a proof DAG by checking local inference, then saturation."""
    facts = {}
    def allowed():
        for d in BASE:
            yield "A:"+d,"BASE",-1,[]
        yield "P:","BASE",-1,[]
        for i,x in s.seeds:
            yield "N:"+x,"SEED",i,[]
        for i,x,y in s.edges:
            yield "N:"+y,"EDGE",i,["N:"+x]
        for x,o in s.hard.items():
            yield "A:"+o,"EXIST",s.decl[x],["N:"+x]
        for i,k,d,*a in s.atoms:
            z = "C:"+str(i)
            if k in CLOSED:
                yield z,("SOURCE" if d is None else "LIFT"),i,([] if d is None else ["A:"+d])
            if k=="root_kind":
                yield "T::"+a[0],"ROOT",i,[z]
            if k=="root" and a[0] in s.hard:
                yield "T::"+s.hard[a[0]],"ROOT",i,["N:"+a[0]]
            if k=="count" and a[1] in ("=",">=",">") and (a[2]>0 or a[1]==">"):
                yield "A:"+a[0],"EXIST",i,[z]
            if k in ("imp","future"):
                path,o = ("L","Imply") if k=="imp" else ("LR","F")
                yield "T:"+path+":"+o,"TYPE",i,["P:"+path]
        for o in s.ops:
            yield "P:L","LEFT",-1,["A:"+o]
            for path in ("","L","LR"):
                z = "T:"+path+":"+o
                yield "A:"+o,"EXIST",-1,[z]
                yield "P:"+path+"L","PATH",-1,[z]
                if path=="L" and o in D:
                    yield "P:LR","PATH",-1,[z]
        yield "A:NonLiteral","LEFT",-1,["P:L"]
        yield "A:"+GB,"LEFT",-1,["P:L"]
        yield "A:"+RH,"HOLES",-1,["P:LL"]
    rules = list(allowed())
    previous = -1
    for r in steps:
        z = r["id"]
        need(z==r["fact"] and z not in facts and r["scope"]=="B", "fact scope or id",z)
        need((z,r["rule"],r["origin"],r["parents"]) in rules, "illegal proof",r)
        need(all(p in facts for p in r["parents"]), "cyclic or missing premise",r)
        level = 1+max((facts[p] for p in r["parents"]),default=-1)
        need(integer(r["layer"]) and previous<=level==r["layer"],"layer",r)
        previous = facts[z] = level
    for z,_,_,ps in rules:
        need(z in facts or not all(p in facts for p in ps),"missing consequence",z)
    return facts


def constant(c, B):
    _,_,_,_,cmp,t = c
    if cmp=="=" and t<=B:
        return None
    u,v = CMP[cmp](0,t), CMP[cmp](B,t)
    return u if u==v else None


def trigger(d):
    if d in BASE+(None,):
        return "ALWAYS"
    return {"NonLiteral":"NON_LITERAL",GB:"LEFT",RH:"HOLES"}.get(d,"LABEL")


def evidence(s):
    """Exact source obligations with the original guard even after a lift."""
    out = []
    for i,j,k,b,d in s.forest:
        if k not in ("atom","body","decl"):
            continue
        entry = s.by_id.get(i,[i,"declare",None])
        name = entry[1]
        raw = s.words[j-1] if name=="count" else None
        out.append([entry,b,trigger(d) if name in CLOSED else "ALL",raw,
                    constant(entry,s.B) if raw is not None else None])
    return sorted(out,key=lambda row:row[0][0])


def caps(s):
    limits,head = {},False
    for g in s.goals:
        if g["op"] in U:
            limits[g["op"]] = s.B
    for atom in s.atoms:
        _,k,d,*a = atom
        if k not in CLOSED:
            continue
        if d in U:
            limits[d] = max(1,limits.get(d,0))
        if k=="count" and a[0] in U and constant(atom,s.B) is None:
            limits[a[0]] = max(limits.get(a[0],0),min(s.B,a[2]+1))
        if k=="root_kind" and trigger(d)!="ALWAYS":
            head = True
    return limits,head


RULES = dict(root_kind="ROOT_LABEL",root="ROOT",direct="DIRECT",below="BELOW",reach="REACH",
             different="DISTINCT",tree="NO_REUSE",tree_ops="NO_REUSE_OP",nnf="NNF",count="COUNT",
             prop="PROP",cnf="CNF",dnf="DNF",disjoint="DISJOINT_AP",global_="GLOBAL_PROP",
             response="RESPONSE",imp="PATH_L",future="PATH_LR")
RULES["global"] = RULES.pop("global_")


def check_syntax(s,a,py):
    # Match the actual producer tree against the independent token parse.
    # Node offsets are scalar indices in Python and UTF-16 offsets on the JVM.
    axis=2 if py else 4
    intervals={(s.spans[i][axis],s.spans[j-1][axis+1],kind):(i,b,d)
               for i,j,kind,b,d in s.forest}
    same(a["declarations"],{name:s.spans[i][axis] for name,i in s.decl.items()},"declarations")
    found=set()
    ids={}
    def walk(node,parent,lo,hi):
        start,stop=node["start"],node["end"]
        k=node["kind"]
        if k=="signature link":
            need(any(z[1]=="link" for z in s.atoms),"unlicensed link")
            return
        branch=k in ("block","and","group","forall")
        if not branch:
            k="body" if (start,stop,"body") in intervals else "atom"
        key=start,stop,k
        need(lo<=start<stop<=hi and key in intervals and key not in found,"syntax span",key)
        found.add(key)
        i,b,d=intervals[key]
        if k=="forall":
            num=node["binderId"]
            domain=node["domain"].replace(" ","")
            same([DOM.get(domain,domain),node.get("name",node.get("binder"))],[d,s.words[i+1]],"binder")
            need(integer(num) and num not in ids.values(),"binder collision")
            ids[i]=num
            parent=i
        if not branch:
            same(b,parent,"lexical owner")
            if not py:
                same(node["binderId"],ids.get(b),"scope id")
            elif "bound" in node:
                same(node["bound"],ids.get(b),"referenced id")
            return
        last=start
        for child in node["children" if py else "parts"]:
            walk(child,parent,last,stop)
            last=child["end"]
    for top in a["syntax"]:
        walk(top,None,0,len(s.text.encode("utf-16-le")))
    need(found=={k for k in intervals if k[2] not in ("decl","dependent")},"execution syntax coverage")
    if not py:
        leaves={k[0]:b for k,(i,b,d) in intervals.items() if k[2] in ("decl","atom","body")}
        guards=[]
        for entry in a["clauses"]:
            c=entry["clause"]
            need(c["offset"] in leaves,"consumer span")
            b=leaves[c["offset"]]
            same(c["binderId"],ids.get(b),"consumer binding")
            if c["trigger"]!="ALWAYS":
                guards.append([c["domain"],c])
        same([[g["when"],g["then"]] for g in a["guards"]],guards,"guard references")


def command(run,r):
    argv=read(run/"command.json")
    eng,mode=r["engine"],r["search"]
    marker=3 if eng=="smt" else 5
    need(argv[marker-1].endswith("/extensions.py" if eng=="smt" else ".extensions.ExtensionMain"),"executable")
    b=r.get("requestedBinaries")
    same(argv[marker+1:marker+5],[eng,mode,"-" if b is None else str(b),r["sampleQuotient"]],"invocation")
    same(argv[marker+7:],[r["smtSession"]] if eng=="smt" else
         [r["reuse"],r["stopRule"]] if mode=="guided" else [],"strategy switches")
    need(eng=="macro" or r["sampleQuotient"]=="off","illegal quotient switch")
    need(mode!="fixed" or integer(b) and 0<=b<2**31,"fixed domain")


def translation(s, a, py):
    """Compare both target dialects with an independent compilation relation."""
    same([a["B"],a["hard"],a["optional"]],[s.B,s.hard,s.optional],"signature")
    goals = a["objectives" if py else "goals"]
    if py:
        same(goals,s.goals,"SMT goals")
        expected = []
        for i,k,d,*args in s.atoms:
            if k not in ("link","old"):
                rule = [k,*args]
                if k in CLOSED and trigger(d)!="ALWAYS":
                    rule = ["when",next((v for v,x in DOM.items() if x==d),d),*rule]
                expected.append(rule)
        if any(r[1]=="link" for r in s.atoms):
            expected.append(["direct","G0","l","Imply0"])
            if any(r[1]=="and12" for r in s.atoms):
                expected.append(["below","And0","Imply0"])
        def clean(seq):
            return [[r[0],r[1].replace(" ",""),*r[2:]] if r[0]=="when" else r for r in seq]
        same(clean(a["rules"]),expected,"SMT execution IR")
        return
    same(a["AP"],s.ap,"propositions")
    same([a["caps"],a["observeFirst"]],list(caps(s)),"fiber observation")
    same(goals,[dict(kind=g["kind"],op=g["op"],maximize=up,items=[
        dict(source=row[0],target=row[-1],port=row[1] if len(row)==3 else "") for row in g["items"]])
        for g,up in zip(s.goals,s.maximize)],"objectives")
    expected,actual = [],[]
    spans = {i:j for i,j,k,b,d in s.forest if k in ("atom","body","decl")}
    for i,k,d,*args in s.atoms:
        if k in ("bool","lhs","rhs","rhs_and","old"):
            continue
        if k=="body":
            rule = "WEAK_C" if any(x[1]=="and12" for x in s.atoms) else "WEAK_A"
        elif k=="link":
            rule,args = "DIRECT",["G0","l","Imply0"]
        elif k=="and12":
            rule,args = "BELOW",["And0","Imply0"]
        else:
            rule = RULES[k]
        u=v=h=cmp=""
        limit = 0
        if rule=="DIRECT":
            u,h,v = args
            h = "C" if s.hard[u] in U else h.upper()
        elif rule=="BELOW":
            v,u = args
        elif k=="count":
            u,cmp,limit = args
        elif args:
            u, = args
        expected.append([rule,s.spans[i][4],s.spans[spans[i]-1][5],d,
                         trigger(d) if k in CLOSED else "ALWAYS",u,v,h,cmp,limit])
    if any((t[1]=="root_kind" and t[2] in (None,*BASE) and t[3]=="G") or
           (t[1]=="root" and t[2] is None and s.hard.get(t[3])=="G") for t in s.atoms):
        expected.extend([["OUTER",*t[1:]] for t in expected if t[0]=="PATH_LR"])
    for entry in a["clauses"]:
        c = entry["clause"]
        actual.append([c[f] for f in ("rule","offset","end","domain","trigger","a","b","port","comparison","limit")])
        same(c["unconditional"],c["trigger"]=="ALWAYS","activation flag")
        same(c["activationLabel"],c["domain"] if c["trigger"]=="LABEL" else None,"label guard")
    same(sorted(actual),sorted(expected),"JVM execution IR")


def bounds(s, facts, plan):
    """Recompute every required leaf, per-label contribution and intermediate intersection."""
    lo = dict.fromkeys(s.ops,0)
    hi = dict.fromkeys(s.ops,s.B)
    required = []
    for o in s.ops:
        ns = [v for v,l in s.hard.items() if l==o]
        if ns:
            required.append((o,len(ns),s.B,tuple(sorted(s.spans[s.decl[v]][4] for v in ns))))
    for i,k,d,*a in s.atoms:
        if not s.domains & {GB,RH} and not any(t[1]=="imp" for t in s.atoms) and trigger(d)!="ALWAYS":
            continue
        if "C:"+str(i) not in facts:
            continue
        x,y = 1,s.B
        if k=="count":
            op,cmp,n = a
            x = n+(cmp==">") if cmp in (">",">=","=") else 0
            y = n-(cmp=="<") if cmp in ("<","<=","=") else s.B
        required.append((a[0],x,y,(s.spans[i][4],)))
    seen = set()
    for r in plan["derivation"]:
        if "candidate" in r:
            o = r["operator"]
            x,y = r["candidate"]
            item = (o,x,y,tuple(sorted(r["offsets"])))
            need(item in required,"unjustified bound",item)
            required.remove(item)
            lo[o],hi[o] = max(lo[o],min(x,s.B+1)), min(hi[o],y)
            same(r["intersection"],[lo[o],hi[o]],"intersection")
        elif "required" in r:
            key = r["required"]
            need(key not in seen and "N:"+key in facts,"required name")
            seen.add(key)
    need(not required and seen==set(s.required)|set(s.hard),"incomplete bound log",required,seen)
    L = max(1,len(s.required))
    unary = sum(lo.get(o,0) for o in U)
    binary = sum(lo.get(o,0) for o in D)
    cap = sum(hi.get(o,0) for o in D)
    k0,k1 = max(binary,L-1),min(s.hi,s.B-L-unary,cap)
    bad = sorted([o for o in s.ops if lo[o]>hi[o]]+(["binary interval"] if k0>k1 else []))
    same(sorted(plan["conflicts"]),bad,"conflicts")
    for k,v in dict(lower=lo,upper=hi,requiredAP=s.required,leafMin=L,unaryMin=unary,binaryMin=binary,
                    kMin=k0,kMax=k1,infeasible=bool(bad)).items():
        same(plan[k],v,"arithmetic "+k)
    same(plan["derivation"][-1],dict(rule="ports and disjoint labels",maxOf=[L-1,binary],
                                    minOf=[s.hi,s.B-L-unary,cap]),"port bound")
    return k0,k1


def witness(s,w,b,objective):
    need(w and w.get("dag") and w.get("objective",objective)==objective,"witness missing")
    graph = [[n["op"],*n["args"]] for n in w["dag"]]
    yes,fit,vec,k = s.evaluate(graph,w["bindings"])
    need(len(graph)<=s.B and k<=b and yes and fit,"rejected source witness",graph)
    same(w["binaryUsed"],k,"actual k")
    same(w["counts"],dict(collections.Counter(g[0] for g in graph)),"object counts")
    same(vec,objective,"measured objective")
    return k

def obs(op,l=(),r=()):
    # Values on the absent child. All universal conditions are vacuous.
    missing = (False,False,True,True,True,True,False,False,True,True,True)
    left,right = l or missing,r or missing
    return (bool(l),left[0],op not in ("X","F","G","Until") and left[2] and right[2],
            left[2],left[2] and right[3],left[4],op=="Imply",op=="F",not r or right[7],
            not l or left[6],left[8])



def sample_shapes(s):
    shapes = set()
    for sign,start,word in s.samples:
        pre,loop = word[:start],word[start:]
        for i in range(1,len(loop)+1):
            if loop[:i]*(len(loop)//i)==loop:
                loop=loop[:i]
                break
        while pre and pre[-1]==loop[-1]:
            loop,pre=[pre[-1]]+loop[:-1],pre[:-1]
        shapes.add((len(pre),len(loop)))
    return sorted(shapes)


def catalog(s,r,table,data):
    """Independently recover the minimum lexical witnesses of both finite keys."""
    limits,first = caps(s)
    unary = [op for op in U if op in s.ops]
    shapes = sample_shapes(s)
    same(r["shapes"],len(shapes),"sample shapes")
    def word_key(w):
        return len(w),tuple(U.index(o) for o in w)
    def temporal(w):
        # Push every complement through the remaining suffix. Then keep
        # the two innermost distinct alternating quantifiers.
        shift,neg,quant = 0,False,[]
        for o in w:
            if o=="X":
                shift += 1
            elif o=="Neg":
                neg = not neg
            else:
                t = ("F" if o=="G" else "G") if neg else o
                if not quant or quant[-1]!=t:
                    quant.append(t)
        return shift,"".join(quant[-2:]),neg
    def finite(key):
        shift,tail,neg = key
        for a,b in shapes:
            for j in range(a+b):
                i=j+shift
                if i>=a+b:
                    i=a+(i-a)%b
                support = (i,) if not tail else tuple(range(min(a,i) if len(tail)==1 else a,a+b))
                yield support,neg,("G" if tail.endswith("G") else "F") if len(support)>1 else ""
    def state(q,w):
        for op in reversed(w):
            q=table[op,(q,)]
        return q
    def global_key(q,w):
        return (q,state(q,w),bool(w),w[:1] if first else (),
                tuple(min(w.count(o),n) for o,n in sorted(limits.items())),temporal(w))
    def sampled(k):
        return k[:-1]+(tuple(finite(k[-1])),) if r["sampleQuotient"]=="on" else k
    candidates = {}
    for q in range(len(data["colors"])):
        layer=[()]
        for depth in range(s.B+1):
            nxt=[]
            for w in sorted(layer,key=word_key):
                k=global_key(q,w)
                if k in candidates:
                    continue
                candidates[k]=w
                nxt.extend((o,)+w for o in unary)
            layer=nxt
            if not layer:
                break
    same(len(candidates),r["globalFibers"],"global coordinate deletion")
    expected = {}
    for k,w in sorted(candidates.items(),key=lambda row:word_key(row[1])):
        expected.setdefault(sampled(k),w)
    seen = set()
    for j,(eid,q,target,word) in enumerate(data["catalog"]):
        w=tuple(word)
        need(j==eid and state(q,w)==target,"catalog transition")
        k=sampled(global_key(q,w))
        need(k not in seen and expected.get(k)==w,"nonminimal or duplicate representative",word)
        seen.add(k)
    need(seen==expected.keys(),"sample coordinate deletion")


def machine(s, folder, r, text):
    """Check the finite simulation relation against the actual registry and generated equations."""
    data = read(folder/"machine.json")
    labels,colors,trans = data["labels"],data["colors"],data["transitions"]
    same(sorted(labels),sorted(s.ap+s.ops),"label table")
    count = len(colors)
    need(count==r["constraintStates"],"class count")
    states = range(count)
    required = set()
    for _,k,d,*a in s.atoms:
        if k in CLOSED and d in (GB,RH):
            required.add("a" if d==GB else "d")
        if k in ("global","response","imp","future"):
            required.add(dict(global_="p",response="h",imp="i",future="f").get(k,"p"))
    table = {}
    operands = {row[2] for row in data["fibers"]}
    equations = set(text.splitlines())
    for op in labels:
        arity = 2 if op in D else int(op in U)
        allargs = list(itertools.product(states,repeat=arity))
        need(len(trans[op])==len(allargs),"total table")
        for args,q in zip(allargs,trans[op]):
            need(integer(q) and q in states,"state id")
            table[op,args] = q
            suffix = "".join(f" and {k}[a].fiber.qo = Q{v}" for k,v in zip(
                        ("left","right") if arity==2 else ("child",),args))
            line = f"all a: active | a.lab = T{labels.index(op)}{suffix} implies a.state = Q{q}"
            if set(args)<=operands:
                need(line in equations,"model transition",line)
    catalog(s,r,table,data)
    height = {table[ap,()]:1 for ap in s.ap}
    for depth in range(2,s.B+1):
        old = set(height)
        for (op,args),q in table.items():
            if set(args)<=old:
                height.setdefault(q,depth)
        if len(old)==len(height):
            break
    eligible=[x for x in data["catalog"] if height.get(x[1],s.B+1)+len(x[3])<=s.B]
    if required:
        # Rebuild reverse distances independently by monotone relaxation.
        need(all(q in states for q in data["accepting"]),"unknown accepting state")
        accept=set(data["accepting"])
        header=next((l for l in text.splitlines() if l.startswith("R.fiber.qo in (")),None)
        need(header and {int(x) for x in re.findall(r"Q(\d+)",header)}==accept,"root acceptance")
        if not any(z[1] in ("nnf","prop","cnf","dnf","body") for z in s.atoms):
            roots={a[0] for _,k,d,*a in s.atoms if k=="root_kind" and trigger(d)=="ALWAYS"}
            if "f" in required and any(t[1]=="root" and s.hard.get(t[3])=="G" for t in s.atoms):
                roots.add("G")
            for (op,args),v in table.items():
                # Root label and the redundant complete outer template are
                # the only other regular profiles in this sublanguage.
                ok=roots<={op} and ("G" not in roots or "f" not in required or
                                   {"i","f"}<=set(colors[v]))
                same(v in accept,ok,"independent root acceptance")
        above={q:0 for q in accept if required-{"a","d"}<=set(colors[q])}
        changed=True
        while changed:
            changed=False
            for (_,args),u in table.items():
                for v in args:
                    if u in above and (v not in above or above[v]>above[u]+1):
                        above[v]=above[u]+1
                        changed=True
        eligible=[x for x in eligible if height[x[1]]+len(x[3])+above.get(x[2],s.B+1)<=s.B] or eligible[:1]
    same(data["fibers"],eligible,"height projection")
    same(len(data["catalog"]),r["sampleFibers"],"catalog size")
    def output(o):
        return sorted(k for k,j in dict(a=0,d=1,p=3,h=5,i=9,f=10).items() if k in required and o[j])
    if required:
        related = {(table[ap,()],obs(ap)) for ap in s.ap}
        previous = set()
        while previous!=related:
            previous = related.copy()
            for op in s.ops:
                for tup in itertools.product(previous,repeat=1+(op in D)):
                    q = table[op,tuple(x[0] for x in tup)]
                    o = obs(op,*(x[1] for x in tup))
                    same(sorted(colors[q]),output(o),"Moore output")
                    related.add((q,o))
        same(sorted(set(q for q,o in related)),list(states),"reachable classes")
        for q,o in related:
            same(sorted(colors[q]),output(o),"state collision")
    need("all e: used | e.fiber.qi = e.target.state" in text,"port state")
    def union(values):
        return " + ".join(values) or "none"
    def qset(bit):
        return union([f"Q{i}" for i,c in enumerate(colors) if bit in c])
    need(len(data["fibers"])==r["encodedFibers"],"encoded fibers")
    entries = data["fibers"]
    for eid,qi,qo,word in entries:
        q = qi
        for op in reversed(word):
            need(op in U,"nonunary word")
            q = table[op,(q,)]
        same(q,qo,"fiber action")
        need(len(word)<s.B and f"E{eid}.qi = Q{qi}\nE{eid}.qo = Q{qo}\n" in text,"fiber binding",eid)
    def member_list(pattern):
        match=re.search(pattern,text)
        need(match is not None,"missing indicator",pattern)
        return [int(x) for x in re.findall(r"[EQ](\d+)",match.group(1))]
    if "fun nonempty:" in text:
        same(member_list(r"fun nonempty: set Fiber \{ (.*) \}"),[e for e,_,_,w in entries if w],"nonempty words")
    declared={}
    for raw,n in re.findall(r"all e: used \| e.fiber in (.*) implies #e.cost = (\d+)",text):
        for item in re.findall(r"E(\d+)",raw):
            need(int(item) not in declared,"multiple charges")
            declared[int(item)]=int(n)
    same(declared,{e:len(w) for e,_,_,w in entries},"private lengths")
    need("some a.lab iff one a.cost" in text and "all e: Port - used | no e.cost" in text,"active costs")
    lits = {op:labels.index(op) for op in s.ops}
    needed = {g["op"] for g in s.goals if g["op"]}
    for row in s.atoms:
        _,k,d,*args = row
        if k=="count" and constant(row,s.B) is None:
            needed.add(args[0])
        if d in s.ops and k in CLOSED:
            needed.add(d)
    need(set(re.findall(r"\bof(\w+): set Unit",text))==needed,"tag set")
    for o in needed:
        need(f"Anchor.cost & Tags.of{o} = (lab.T{lits[o]}).cost" in text,"anchor charge",o)
        if o in D:
            need(f"no Port.cost & Tags.of{o}" in text,"binary charge")
        else:
            groups = collections.defaultdict(list)
            for eid,qi,qo,w in entries:
                groups[w.count(o)].append("E"+str(eid))
            for n,g in groups.items():
                need(f"all e: used | e.fiber in ({union(g)}) implies #(e.cost & Tags.of{o}) = {n}" in text,
                     "private cost",o,n)
    for bit in required-{"a","d"}:
        need(f"fact {{ R.fiber.qo in ({qset(bit)}) }}" in text,"structural output",bit)
    guards = []
    for row in s.atoms:
        i,k,d,*a = row
        if k not in CLOSED or trigger(d)=="ALWAYS":
            continue
        if d in (GB,RH):
            left = "R.fiber.qo in ("+qset("a" if d==GB else "d")+")"
        elif d=="NonLiteral":
            left = "(R.fiber in nonempty) or (R.target.lab not in lit)"
        else:
            left = f"some (Tags.of{d})"
        if k=="root_kind":
            words = union([f"E{e}" for e,_,_,w in entries if w and w[0]==a[0]])
            rhs = f"R.fiber in ({words}) or (R.fiber not in nonempty and R.target.lab=T{lits[a[0]]})"
        else:
            rhs = {True:"no none",False:"some none",None:f"(#(Tags.of{a[0]})) {a[1]} {a[2]}"}[constant(row,s.B)]
        guards.append(f"fact {{ ({left}) implies ({rhs}) }}")
    same(sorted(l for l in text.splitlines() if l.startswith("fact { (") and ") implies (" in l),
         sorted(guards),"guard applications")
    need(f"#(lab.bin) <= {min(r['b'],r['slotCount'])}\n" in text and
         "all disj c, d: Carrier | no c.cost & d.cost" in text and
         "active = R.target.*graph" in text,"carrier scope")
    return sha((folder/"machine.json").read_bytes())


def explicit(s,text):
    domains = {GB:"childrenAndSelfOf[root.l]", RH:"(childrenAndSelfOf[root.l.l] + childrenAndSelfOf[root.l.r.l])"}
    for row in s.atoms:
        i,k,d,*a = row
        if k=="imp" or k=="future":
            need(("fact { root.l in Imply }" if k=="imp" else "fact { root.l.r in F }") in text,"subset model")
        if d not in domains:
            continue
        if k in CLOSED:
            rhs = f"root in {a[0]}" if k=="root_kind" else {
                True:"no none",False:"some none",None:f"(#(reach & {a[0]})) {a[1]} {a[2]}"}[constant(row,s.B)]
            need(f"fact {{ (some {domains[d]}) implies ({rhs}) }}" in text,"explicit trigger")
        else:
            need(domains[d]+" in Literal+Neg+And+Or+Imply" in text,"explicit subtree")
    need(f"#reach <= {s.B}" in text,"explicit scope")


def lines(p):
    return [json.loads(l,object_pairs_hook=unique) for l in p.read_bytes().splitlines()]


def threshold(q):
    if q["kind"]=="CHECK" and q["level"] is not None:
        return q["level"],q["threshold"]
    if q.get("probe") is not None:
        return q["probe"]["level"],q["probe"]["value"]
    return None,None


def upper(s,g):
    return len(g["items"]) if g["kind"].startswith("retain") else s.B


def decision(s,q,pool,b):
    i,t = threshold(q)
    def satisfies(v,k):
        if k>b or q.get("size",v[-1])!=v[-1] or q["locks"]!=v[:len(q["locks"])]:
            return False
        if q["kind"]=="DELTA":
            return k==b and s.key(v)<s.key(q["incumbent"])
        return i is None or (v[i]>=t if s.maximize[i] else v[i]<=t)
    sat = q["status"]=="SAT"
    need(q["status"] in ("SAT","UNSAT") and q["status"]==q["backendStatus"],"unknown decision")
    if sat:
        k = witness(s,q["witness"],b,q["objective"])
        need(satisfies(q["objective"],k),"query witness")
    else:
        need(not q.get("witness") and q.get("objective") is None,"negative witness")
    if pool is not None:
        same(sat,any(satisfies(v,k) for _,_,(hard,fit,v,k) in pool if hard and fit),"source decision")


def optimize(s,eng,qs,r,prev):
    b = r["b"]
    if eng=="tiny":
        need(len(qs)==1 and qs[0]["kind"]=="ENUMERATION" and qs[0]["complete"],"enumeration")
        same(qs[0].get("objective"),r.get("objective"),"enumeration optimum")
        return
    z3 = eng=="smt"
    cur = 0
    locks = []
    def probe(level=None,target=None,delta=False):
        nonlocal cur
        for n in range(1,(s.B if z3 else 1)+1):
            need(cur<len(qs),"missing threshold",level,target)
            q,cur = qs[cur],cur+1
            same(q["locks"],locks,"lock")
            same(q["kind"],"CHECK" if z3 else "DELTA" if delta else "DECISION","query mode")
            same(threshold(q),(level,target),"threshold")
            if z3:
                same(q["size"],n,"SMT size coverage")
            elif level is not None:
                same(q["probe"]["relation"],">=" if s.maximize[level] else "<=","direction")
            if delta:
                same([q["previousB"],q["incumbent"]],[b-1,prev["objective"]],"DELTA premise")
            if q["status"]=="SAT":
                return q["objective"]
    delta = qs[0]["kind"]=="DELTA"
    if delta:
        need(prev and prev["status"]=="OPTIMAL","DELTA base")
    best = probe(delta=delta)
    if best is None and delta:
        same(r["levels"],[dict(kind="DELTA_EXCLUSION",priorProof=f"round-{b-1}/result.json",
                originB=prev["originB"],exclusion=f"round-{b}/query-0.als",incumbent=prev["objective"])],"inheritance proof")
        for k in ("dag","bindings","objective","originB"):
            same(r[k],prev[k],"inherited "+k)
    elif best is None:
        need(r["status"]=="UNSAT","empty search")
    else:
        same(len(r["levels"]),len(s.goals),"lock count")
        for i,(g,up) in enumerate(zip(s.goals,s.maximize)):
            bottom,top = int(g["kind"]=="min-size"),upper(s,g)
            lo,hi = (bottom,top) if z3 else (best[i],top) if up else (bottom,best[i])
            while lo<hi:
                mid = (lo+hi+up)//2
                w = probe(i,mid)
                if w is None:
                    if up:
                        hi = mid-1
                    else:
                        lo = mid+1
                else:
                    best = w
                    if up:
                        lo = w[i]
                    else:
                        hi = w[i]
            level = r["levels"][i]
            extreme = (top if up else bottom)==lo
            sign = ">=" if up else "<="
            reason = "RANGE" if extreme else "UNSAT_ALL_SIZES" if z3 else f"UNSAT {sign} {lo+(1 if up else -1)}"
            same([level[k] for k in ("level","previous","range","direction","locked","exclusion")],
                 [i,locks,[bottom,top],"MAX" if up else "MIN",lo,reason],"level")
            need(best[i]==lo,"unattained lock")
            locks.append(lo)
        same(locks,r["objective"],"optimum")
    same(cur,len(qs),"unused decision")

def search(s, run, res, a, facts, pool):
    eng,mode,rr = res["engine"],res["search"],res["rounds"]
    original = s.original
    fixed = mode=="fixed"
    guided = mode=="guided"
    need(mode in ("full","guided","fixed","adaptive") and (not guided or eng=="macro"),"strategy")
    need(not res["fallback"] and res["metricsComplete"] is True,"incomplete or fallback")
    same(res["domain"],"FIXED" if fixed else "FULL_B","result domain")
    end = s.hi
    low = min(s.hi,res["requestedBinaries"]) if fixed else 0 if mode=="adaptive" else s.hi
    if guided:
        f = read(run/"bound-proof.json")
        plan = res["binaryPlan"]
        same(a["binaryPlan"],plan,"plan")
        same(f["binaryPlan"],plan,"bound proof")
        low,end = bounds(s,facts,plan)
        enhanced = res["stopRule"]=="enhanced"
        same(f["directions"],["MAX" if u else "MIN" for u in s.maximize],"priorities")
        same(f["K0"],s.hi,"binary universe")
        same(f["rounds"],[dict(b=r["b"],proof=r["evidence"],queries=f"round-{r['b']}/queries.jsonl") for r in rr],"proof path")
        need(bool(rr)!=plan["infeasible"],"static contradiction")
    else:
        enhanced = False
        need(rr,"no decision")
    extrema = [plan["upper" if up else "lower"][g["op"]] if enhanced and g["op"] else
               upper(s,g) if up else 0 for g,up in zip(s.goals[:-1],s.maximize)]
    prev,charge,models,residual = None,0,0,None
    cert = "STATIC_UNSAT" if not rr else "CONTINUE"
    need({p.name for p in run.glob("round-*")}=={f"round-{r['b']}" for r in rr},"round coverage")
    for t,summary in enumerate(rr):
        b = low+t
        need(cert=="CONTINUE" and b<=end and summary["b"]==b and summary["costScope"]==s.B,"prefix",b)
        same(summary["evidence"],f"round-{b}/result.json","round path")
        rd = run/f"round-{b}"
        r = read(rd/"result.json")
        for k,v in summary.items():
            same(r[k],v,"summary "+k)
        need(r["status"] in ("OPTIMAL","UNSAT"),"interrupted")
        if eng in ("macro","atlas-b"):
            same(r["representation"],"MACRO" if eng=="macro" else "ATLAS_B","representation")
        v = r["objective"]
        same(r["status"],"OPTIMAL" if v else "UNSAT","status")
        if v:
            witness(s,r,b,v)
        else:
            need(not r.get("dag") and not r.get("bindings"),"stale witness")
        if pool is not None:
            same(v,s.optimum(pool,b),"exhaustive prefix")
        qs = lines(rd/"queries.jsonl")
        events = lines(rd/"events.jsonl")
        need(len(qs)==r["solverCalls"]>0 and len(events)==2*len(qs),"charge")
        if eng=="macro":
            same(r["sampleQuotient"],res["sampleQuotient"],"quotient")
            need((qs[0]["kind"]=="DELTA")==bool(prev and prev["objective"] and res.get("reuse") in ("both","delta")),"delta use")
        base = None
        for number,q in enumerate(qs):
            charge += 1
            same([q["callId"],q["b"]],[charge,b],"query id")
            start,ret = events[2*number:2*number+2]
            same([start["event"],ret["event"],ret["backendStatus"]],["START","RETURN",q["status"]],"dispatch")
            for field in ("b","locks","callId","kind","probe","incumbent","model","size","level","threshold","sessionId"):
                same([start.get(field),ret.get(field)],[q.get(field)]*2,"dispatch "+field)
            decision(s,q,pool,b)
            if eng=="tiny":
                continue
            models += 1
            same(q["model"],f"query-{number}."+("smt2" if eng=="smt" else "als"),"model link")
            text = (rd/q["model"]).read_bytes().decode().replace("\r\n","\n")
            if eng=="smt":
                need(text.strip().endswith("(check-sat)") and "(assert" in text,"SMT query")
                if _schema:
                    need(_schema.smt(*original,q,res["smtSession"],text),"complete SMT model")
                continue
            extra = [f"fact {{ score{j} = {value} }}" for j,value in enumerate(q["locks"])]
            if q["probe"]:
                p = q["probe"]
                extra.append(f"fact {{ score{p['level']} {p['relation']} {p['value']} }}")
            if q["kind"]=="DELTA":
                clauses = []
                for j,x in enumerate(q["incumbent"]):
                    terms = [f"score{h} = {y}" for h,y in enumerate(q["incumbent"][:j])]
                    terms.append(f"score{j} {'>' if s.maximize[j] else '<'} {x}")
                    clauses.append("("+" and ".join(terms)+")")
                extra.append(f"fact {{ #(lab.bin) > {b-1} and ({' or '.join(clauses)}) }}")
            ending = "".join(line+"\n" for line in extra)
            need(text.endswith(ending),"actual model threshold")
            main = text.removesuffix(ending)
            if base is None:
                base = main
                if _schema:
                    same(sha(base.encode()),_schema.alloy(*original,eng,b,res["sampleQuotient"]),"complete Alloy model")
                need(base.rstrip().endswith("}") and base.count("fun score")==len(s.goals),"score functions")
                if eng=="macro":
                    machine(s,rd,r,base)
                else:
                    explicit(s,base)
            else:
                need(base==main,"changing query base")
        optimize(s,eng,qs,r,prev)
        residual = b+1+plan["leafMin"]+plan["unaryMin"] if enhanced else b+2
        tag = "GUIDED_" if guided else ""
        if fixed:
            cert = "FIXED"
        elif b==end:
            cert = tag+"EXHAUSTED"
        elif v and v[:-1]==extrema and v[-1]<=residual:
            cert = tag+("PREFIX_BOUND" if extrema else "SIZE_BOUND")
        same(r["certificate"],cert,"prefix stop")
        prev = r
    need(cert!="CONTINUE","truncated")
    same([res["certificate"],res["solverCalls"],res["totalSolverCalls"]],[cert,charge,charge],"termination")
    for name in ("elapsedMs","compileMs","verifyMs","solverMs"):
        same(res[name],sum(r[name] for r in rr),"aggregate "+name)
    if prev:
        for k in ("status","objective","dag","bindings","levels","b"):
            same(res.get(k),prev.get(k),"final "+k)
    else:
        same([res["status"],res["objective"],res.get("dag")],["UNSAT",None,None],"static result")
    if guided:
        for k,v in dict(extrema=extrema,residual=residual,lastB=prev and prev["b"],objective=res["objective"],
                        certificate=cert,stopRule=res["stopRule"]).items():
            same(f[k],v,"stop "+k)
    if pool is not None:
        same(res["objective"],s.optimum(pool,low if fixed else s.hi),"full optimum")
    return models


def signature(s,r):
    return dict(request=s.request,trace=s.trace,B=s.B,AP=s.ap,operators=s.ops,adapter=s.adapter,
                directions=["max" if u else "min" for u in s.maximize],
                mode={k:r.get(k) for k in ("engine","search","requestedBinaries","sampleQuotient","reuse","stopRule","smtSession")},
                coordinates=["byteStart","byteEnd","scalarStart","scalarEnd","utf16Start","utf16End"])


def versioned(run, result):
    if "materialization" in (result.get("options") or {}) or result.get("protocol") or result.get("semantics") in ("atlas-release","atlas-paper-cost"):
        return True
    # L4 commands are argv lists. A versioned command cannot be downgraded
    # by deleting the tags on its result.
    command=run/"command.json"
    return command.is_file() and type(read(command)) is dict


def verify(request,run,exhaustive=False,payload=None,pool=None,config=None,timeout_ms=None):
    r = read(run/"result.json")
    if config is not None or timeout_ms is not None or versioned(run,r):
        from audit5.certificate import verify as release_verify
        return release_verify(request,run,exhaustive=exhaustive,payload=payload,config=config,timeout_ms=timeout_ms)
    try:
        s = Source(request,payload)
    except (ValueError,TypeError,KeyError,IndexError):
        need(r["status"] in ("UNSUPPORTED","INVALID_INPUT") and not r.get("solverCalls")
             and not r.get("dag") and not r.get("certificate") and not r.get("rounds")
             and not list(run.glob("round-*")) and not (run/"source-proof.json").exists(),"rejection dispatch")
        return dict(inputRejected=True,decisions=0)
    need(r["status"] in ("UNSAT","OPTIMAL"),"incomplete status",r["status"])
    same([r["requestSha256"],r["traceSha256"],sha((run/"request.json").read_bytes()),sha((run/"input.trace").read_bytes())],
         [s.request,s.trace]*2,"input bytes")
    proof = read(run/"source-proof.json")
    same([proof["version"],proof["language"]],[1,"L4"],"proof protocol")
    same(proof["identity"],signature(s,r),"request scope")
    same(proof["spans"],s.spans,"byte coordinates")
    same(proof["occurrences"],s.forest,"source binding tree")
    same(proof["obligations"],evidence(s),"source obligation")
    facts = closure(s,proof["derivations"])
    a = read(run/"analysis.json")
    same(a["derivations"],proof["derivations"],"executed proofs")
    same(a,proof["consumers"],"execution link")
    check_syntax(s,a,r["engine"]=="smt")
    translation(s,a,r["engine"]=="smt")
    command(run,r)
    if pool is None and (exhaustive or r["engine"]=="tiny" or s.B<=3):
        pool = list(s.enumerate())
    models = search(s,run,r,a,facts,pool)
    same(proof["rounds"],r["rounds"],"prefix references")
    same(proof["outcome"],{k:r.get(k) for k in ("status","certificate","domain","objective","dag","bindings")},"outcome")
    files = {p.relative_to(run).as_posix():sha(p.read_bytes()) for p in run.glob("round-*/*")
             if p.suffix in (".als",".smt2",".json",".jsonl",".txt")}
    same(proof["files"],files,"file linkage")
    return dict(sourceTransformation=True,witness=bool(r["dag"]),decisions=models,
                modelAttribution="reconstructed" if _schema is not None else "unverified-detached",
                modelReplay="separate",conditionalOptimum=True,exhaustiveOptimum=pool is not None,
                enumerated=None if pool is None else len(pool),prefixes=len(r["rounds"]),steps=len(facts))


def main():
    cli = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    cli.add_argument("--request",type=Path,required=True)
    cli.add_argument("--run",type=Path,required=True)
    cli.add_argument("--out",type=Path,required=True)
    cli.add_argument("--config",type=Path,help="external release options JSON")
    cli.add_argument("--timeout-ms",type=int,help="external original timeout")
    cli.add_argument("--history",action="store_true")
    cli.add_argument("--exhaustive",action="store_true")
    cli.add_argument("--archived-trace",type=Path)
    args = cli.parse_args()
    seen={}
    for i,token in enumerate(sys.argv[1:],1):
        key,eq,value=token.partition("=")
        if key not in ("--config","--request","--run","--timeout-ms","--archived-trace","--out"): continue
        if not eq: value=sys.argv[i+1]
        if seen.setdefault(key,value)!=value: cli.error("conflicting values for "+key)
    if args.history and (args.config or args.timeout_ms is not None):
        cli.error("release options cannot verify L4 history")
    args.out.mkdir(parents=True,exist_ok=False)
    payload = args.archived_trace.read_bytes() if args.archived_trace else None
    try:
        if args.history:
            need(not versioned(args.run,read(args.run/"result.json")),"release run is not L4 history")
        if args.config:
            from audit5.certificate import external_path
            external_path(args.config,args.run,"configuration")
        options=read(args.config) if args.config else None
        if args.config: need(type(options) is dict,"external configuration must be an object")
        value = history(Source(args.request,payload),args.run) if args.history else verify(
            args.request,args.run,args.exhaustive,payload,config=options,timeout_ms=args.timeout_ms)
    except Exception as exc:
        (args.out/"rejected.txt").write_text(str(exc)+"\n")
        raise
    (args.out/"checked.json").write_text(json.dumps(value,indent=2)+"\n")
    print(json.dumps(value))


if __name__=="__main__":
    main()
