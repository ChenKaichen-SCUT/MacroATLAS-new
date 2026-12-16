"""Independent v1 parser. Only trace decoding and LTL semantics come from the older Python oracle."""
from dataclasses import dataclass
import json
import operator
from enum import Enum
import re

from rq1_exact_smt import parse_task, BINARY

OP = dict(Neg="!", F="F", G="G", X="X", And="&", Or="|", Imply="->", Until="U")
FULL = {v: k for k, v in OP.items()}
CMP = {"=": operator.eq, "<=": operator.le, ">=": operator.ge, "<": operator.lt, ">": operator.gt}
ID = r"[a-zA-Z_][a-zA-Z_0-9]*"
TOKEN = re.compile(r"//[^\n]*|--[^\n]*|/\*.*?\*/|" + ID + r"|\d+|->|&&|<=|>=|[^\s]", re.S)
FIXED = {
    "different": "no l & r",
    "imp": "root.l in Imply",
    "future": "root.l.r in F",
    "lhs": "Imply0.l = x0 or (Imply0.l in And and Imply0.l.l = x0)",
    "rhs": "Imply0.r = x1 or (Imply0.r in Or and Imply0.r.l = x1)",
    "rhs_and": "Imply0.r = And0 or (Imply0.r in Or and Imply0.r.l = And0)",
    "and12": "(And0->x1 + And0->x2) in subDAG[Imply0.r]",
}
GRAMMAR = [(kind, re.escape(" ".join(TOKEN.findall(text)))) for kind, text in FIXED.items()]
GRAMMAR.extend([
    ("root_kind", rf"root in ({ID})"), ("root", rf"root = ({ID})"),
    ("reach", rf"({ID}) in (?:childrenAndSelfOf \[ root \]|root \. \* \( l \+ r \))"),
    ("below", rf"({ID}) in childrenOf \[ ({ID}) \]"),
    ("direct", rf"({ID}) \. (l|r) = ({ID})"),
    ("count", rf"# \( ({ID}) & childrenAndSelfOf \[ root \] \) (<=|>=|=|<|>) ([0-9]+)"),
    ("old", rf"maxsome \[ 2 \] subDAG \[ root \] & \( ({ID} -> {ID}(?: \+ {ID} -> {ID})*) \)"),
])


class Domain(str, Enum):
    ALL = "DAGNode"
    LITERALS = "Literal"
    OPS = "DAGNode - Literal"
    WHOLE = "root.*(l+r)"
    ARG = "childrenAndSelfOf[root.l]"
    HOLES = "childrenAndSelfOf[root.l.l] + childrenAndSelfOf[root.l.r.l]"
    NOT = "Neg"
    NEXT = "X"
    EVENTUALLY = "F"
    ALWAYS = "G"
    AND = "And"
    OR = "Or"
    IMPLIES = "Imply"
    UNTIL = "Until"


DOMAINS = {" ".join(TOKEN.findall(d.value)):d for d in Domain}
INHABITED = {Domain.ALL,Domain.LITERALS,Domain.WHOLE}
ALPHABET = "v in (Literal + Neg + And + Or + Imply)"
BOUND = {
    Domain.ALL: [("tree","lone v.~(l+r)"),("prop",ALPHABET),("bool","v in (Literal + Neg + And + Or)")],
    Domain.OPS: [("tree_ops","lone v.~(l+r)")],
    Domain.NOT: [("nnf","v.l in Literal")],
    Domain.OR: [("cnf","no childrenOf[v] & And")],
    Domain.AND: [("dnf","no childrenOf[v] & Or")],
    Domain.WHOLE: [("disjoint","(v.l.*(l+r) & v.r.*(l+r) & Literal) = none")],
    Domain.ARG: [("global",ALPHABET)],
    Domain.HOLES: [("response",ALPHABET)]
}
CAPTURE=set(OP)|{"root","Literal","DAGNode","l","r","childrenOf","childrenAndSelfOf","subDAG"}


class Unsupported(ValueError):
    pass


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def unique(pairs):
    result = {}
    for k, v in pairs:
        need(k not in result, f"duplicate JSON key {k}")
        result[k] = v
    return result


@dataclass(frozen=True)
class Goal:
    kind: str
    op: str = ""
    items: tuple = ()

    @property
    def maximum(self):
        return self.kind.startswith("retain-") or self.kind == "max-count"

    def upper(self, B):
        return len(self.items) if self.kind.startswith("retain-") else B


class Spec:
    def __init__(self, request):
        obj = json.loads(request.read_bytes(), object_pairs_hook=unique)
        need(isinstance(obj, dict) and {"schema", "B", "trace"} <= obj.keys() <=
             {"schema", "B", "trace", "optional", "objectives"}, "v1 fields")
        need(type(obj["schema"]) is int and obj["schema"] == 1 and type(obj["B"]) is int
             and 1 <= obj["B"] <= 2147483647 and isinstance(obj["trace"], str), "schema, B or trace")
        self.B = obj["B"]
        self.task = parse_task(request.parent / obj["trace"], self.B, self.B-1, "extensions")
        self.hi = self.B-1 if set(self.task.operators).intersection(BINARY) else 0
        self.aps = {f"x{i}" for i in range(self.task.ap)}
        self.hard, self.optional = {}, {}
        self.rules, self.old = [], None
        self._parse()
        opt = obj.get("optional", {})
        need(isinstance(opt, dict), "optional must be an object")
        for key, label in opt.items():
            self._decl(key, label, self.optional)
        self.names = {**self.hard, **self.optional}
        self.goals = self._goals(obj)
        self._references()
        self.derivations = self._derive()

    def _operator(self, name):
        need(isinstance(name, str) and OP.get(name) in self.task.operators, f"unknown or excluded signature {name}")
        return name

    def _decl(self, key, label, target):
        self._operator(label)
        need(re.fullmatch(label+r"[0-9]+", key) and key not in self.hard and key not in self.optional,
             f"duplicate or mistyped declaration {key}")
        target[key] = label

    def _parse(self):
        src = self.task.custom
        toks = [t for t in TOKEN.finditer(src) if not t[0].startswith(("//","--","/*"))]
        words = [t[0] for t in toks]
        stack = []
        pairs = {"(":")","{":"}","[":"]"}
        for t in toks:
            w = t[0]
            need(not (w == "/" and src.startswith("/*",t.start())), f"unclosed comment at offset {t.start()}")
            if w in pairs:
                stack.append(pairs[w])
            if w in pairs.values():
                need(stack and w==stack.pop(), f"unmatched {w} at offset {t.start()}")
        need(not stack, f"missing delimiter at offset {len(src)}")
        self.syntax, self.declarations = [], {}
        self.origins = []
        self.index = {t.start(): i for i,t in enumerate(toks)}
        i = 0

        def pos():
            return toks[i].start() if i<len(toks) else len(src)

        def peek():
            return words[i] if i<len(words) else ""

        def match(pattern):
            nonlocal i
            m = re.match(pattern+r"(?= |$)", " ".join(words[i:]))
            if m:
                i += 1+m[0].count(" ")
            return m

        def expect(w):
            nonlocal i
            need(peek()==w, f"expected {w} at offset {pos()}")
            i += 1

        serial = 0

        def bind(v):
            nonlocal serial
            need(v not in "abstract all and assert as but check disjoint disj else enum exactly exhaustive exh expect extends soft fact for fun iden iff implies Int int in let lone module none not no softno one open or partition part pred private run seq set sig some maxsome minsome String sum this univ true false".split(), "reserved binder "+v)
            if v in CAPTURE:
                raise Unsupported(f"ambiguous binder {v} at offset {pos()}")
            serial += 1
            return serial

        def exact(text):
            return match(re.escape(" ".join(TOKEN.findall(text))))

        def dependent(v):
            start = pos()
            expect("{")
            parts = []
            for raw in [f"childrenOf[{v}] | % in (Literal + And + Or + Neg)",
                        f"childrenOf[{v}] & Neg | %.l in Literal",
                        f"childrenAndSelfOf[{v}.l] & Or | no childrenOf[%] & And",
                        f"childrenAndSelfOf[{v}.r] & And | no childrenOf[%] & Or"]:
                begin=pos()
                q=match(rf"all ({ID}) :")
                if not q or q[1]==v or not exact(raw.replace("%",q[1])):
                    raise Unsupported(f"dependent weakening rule at offset {begin}")
                parts.append(dict(name=q[1],binderId=bind(q[1]),start=begin,end=toks[i-1].end(),pattern=raw))
            if peek()!="}":
                raise Unsupported(f"extra dependent rule at offset {pos()}")
            expect("}")
            return dict(kind="body",args=(),start=start,end=toks[i-1].end(),dependent=parts,
                        references=["Literal","And","Or","Neg"])

        def primary(scope):
            nonlocal i
            start = pos()
            if q := match(rf"all ({ID}) :"):
                if scope is not None:
                    raise Unsupported(f"nested binding at offset {start}")
                v = q[1]
                identity=bind(v)
                head=i
                while i<len(words) and words[i] not in ("|","{","}"):
                    i+=1
                symbol=" ".join(words[head:i])
                if symbol not in DOMAINS:
                    raise Unsupported(f"unsupported domain at offset {start}")
                domain=DOMAINS[symbol]
                if domain.value in OP:
                    need(OP[domain.value] in self.task.operators,"excluded signature at offset "+str(start))
                info=dict(name=v,binderId=identity,domain=domain)
                if domain==Domain.IMPLIES and peek()=="{":
                    body=dependent(v)
                else:
                    expect("|")
                    body=expression(info)
                return dict(kind="forall",**info,children=[body],start=start,end=body["end"])
            if scope is not None:
                for kind,raw in BOUND.get(scope["domain"],()):
                    pattern=re.sub(r"\bv\b",scope["name"],raw)
                    if m := exact(pattern):
                        return dict(kind=kind,args=(),bound=scope["binderId"],references=re.findall(ID,m[0]),
                                    start=start,end=toks[i-1].end())
            if peek()=="(" and words[i+2:i+3]!=["->"]:
                i+=1
                inner=expression(scope)
                expect(")")
                return dict(kind="group",children=[inner],start=start,end=toks[i-1].end())
            for kind, regex in [*GRAMMAR,("member",rf"({ID}) \. (l|r) in ({ID})")]:
                if m := match(regex):
                    return dict(kind=kind,args=m.groups(),references=re.findall(ID,m[0]),start=start,end=toks[i-1].end())
            rest = " ".join(words[i:i+12])
            if re.match(rf"(?:(?:all|some|no|lone|one|let|not|or) |root \.|# DAGNode|{ID} (?:in |\. [lr] (?:\.|in)))",rest):
                raise Unsupported(f"unsupported relation at offset {start}: {rest}")
            raise ValueError(f"missing or invalid clause at offset {start}: {rest}")

        def expression(scope=None):
            nonlocal i
            parts=[primary(scope)]
            while peek() in ("and","&&"):
                i+=1
                parts.append(primary(scope))
            if peek()=="or" or words[i:i+2]==["|","|"] or (len(parts)>1 and
                    any(p["kind"] in ("lhs","rhs","rhs_and") for p in parts)):
                raise Unsupported(f"disjunction at offset {pos()}")
            return parts[0] if len(parts)==1 else dict(kind="and",start=parts[0]["start"],end=parts[-1]["end"],children=parts)

        def lower(node, env=None):
            kind = node["kind"]
            where = f' at offset {node["start"]}'
            if kind=="forall":
                lower(node["children"][0],{k:node[k] for k in ("name","domain","binderId")})
                return
            if "children" in node:
                for child in node["children"]:
                    lower(child,env)
                return
            args = node["args"]
            refs = set(node["references"])
            for name in refs-({env["name"]} if env else set()):
                if name in OP:
                    need(OP[name] in self.task.operators, "excluded "+name+where)
                if re.fullmatch(r"x[0-9]+",name):
                    need(name in self.aps, "out of range "+name+where)
            if kind=="member":
                v,port,target = args
                if env and env["name"]==v:
                    need((port=="l" or env["domain"].value not in {"F","G","X","Neg"}) and
                         target in (set(OP)|{v}|self.aps|self.hard.keys()|{"Literal","DAGNode"}),"invalid child"+where)
                raise Unsupported("extra bound relation"+where)
            if env and kind!="body" and node.get("bound")!=env["binderId"] and (
                    kind not in ("count","root_kind") or env["name"] in refs):
                raise Unsupported("non-closed consequent"+where)
            if kind=="old":
                need(self.old is None, "multiple legacy objectives"+where)
                self.old = [x.split(" -> ") for x in args[0].split(" + ")]
                return
            if kind in ("count","root_kind"):
                need(args[0] in OP,"unknown operator"+where)
                if kind=="count":
                    n = args[2].lstrip("0") or "0"
                    args = (*args[:2],min(self.B+1,int(n) if len(n)<=10 else self.B+1))
                if env and env["domain"] not in INHABITED:
                    kind,args="when",(env["domain"],kind,*args)
            self.rules.append((kind,*args))
            self.origins.append(dict(start=node["start"],end=node["end"],scope=env))
        link = False
        while i<len(toks):
            start = pos()
            decl = match(rf"one sig ({ID}) extends ({ID}) \{{ \}}( \{{ l = Imply0 \}})?")
            if decl:
                key,label,body = decl.groups()
                self._decl(key,label,self.hard)
                self.declarations[key]=start
                if body:
                    need(key=="G0","unsupported signature body")
                    link=True
                continue
            if peek() in ("pred","fun","open","abstract","sig"):
                raise Unsupported(f"unsupported statement at offset {pos()}")
            expect("fact")
            expect("{")
            children = [expression()]
            while peek()!="}":
                children.append(expression())
            expect("}")
            self.syntax.append(dict(kind="block",start=start,end=toks[i-1].end(),children=children))
        for node in self.syntax:
            lower(node)
        kinds = {rule[0] for rule in self.rules}
        if kinds & {"cnf","dnf","bool"} and not ({"bool","nnf"} <= kinds and kinds & {"cnf","dnf"}):
            raise Unsupported("incomplete normal form at program end")
        scopes={a["scope"]["domain"] for a in self.origins if a["scope"]}
        if kinds & {"imp","future"}:
            if not {"imp","future"}<=kinds or (Domain.HOLES not in scopes and
                    ("root_kind","G") not in self.rules and not any(
                        row[0]=="root" and self.hard.get(row[1])=="G" for row in self.rules)):
                raise Unsupported("incomplete response at program end")
        weak = kinds & {"body","lhs","rhs","rhs_and","and12"}
        if weak or link:
            need("Imply0" in self.hard and ("and12" not in kinds or "And0" in self.hard),"missing weakening identity at offset 0")
            if not (link and ("root","G0") in self.rules and
                    weak in ({"body","lhs","rhs"}, {"body","lhs","rhs_and","and12"})):
                raise Unsupported("incomplete weakening at program end")
            self.rules.append(("direct","G0","l","Imply0"))
            if "and12" in kinds:
                self.rules.append(("below","And0","Imply0"))
        robot = {"And0->G0","G0->Neg0","Neg0->x2","And0->F0","F0->x0"}
        other = {"And0->F0","F0->x0","And0->F1","F1->x1"}
        edges = {"->".join(row) for row in (self.old or [])}
        if (edges == robot or edges == other and "nnf" in kinds) and {"tree_ops","different"} <= kinds and ("root_kind","And") in self.rules:
            for n in {a for a, _ in self.old}:
                need(n in self.hard, f"missing Robot declaration {n}")
                self.optional[n] = self.hard.pop(n)

    def _goals(self, obj):
        need(self.old is None or "objectives" not in obj, "mixed old/new objectives")
        default = ([dict(kind="retain-pairs", items=self.old)] if self.old is not None else []) + [dict(kind="min-size")]
        raw = obj.get("objectives", default)
        need(isinstance(raw,list) and raw, "empty or invalid objectives")
        result = []
        for g in raw:
            need(isinstance(g,dict) and isinstance(g.get("kind"),str), "invalid goal")
            kind = g["kind"]
            if kind == "min-size":
                need(len(g) == 1, "size fields")
                result.append(Goal(kind))
            elif kind in ("max-count","min-count"):
                need(set(g)=={"kind","op"}, "count fields")
                result.append(Goal(kind, self._operator(g["op"])))
            else:
                need(kind in ("retain-pairs","retain-ports") and set(g)=={"kind","items"}
                     and isinstance(g["items"],list), "invalid retention fields")
                ports = kind=="retain-ports"
                seen = {}
                for row in g["items"]:
                    need(isinstance(row,list) and len(row)==2+ports and all(isinstance(x,str) for x in row), "bad retention item")
                    u, v = row[0], row[-1]
                    need(u in self.names and (v in self.names or v in self.aps), f"unknown endpoint in {row}")
                    if ports:
                        need(row[1] in (("L","R") if OP[self.names[u]] in BINARY else ("C",)), "bad port")
                        need(seen.setdefault((u,row[1]),v)==v, "conflicting old targets")
                result.append(Goal(kind,items=tuple(dict.fromkeys(map(tuple,g["items"])))))
        need(result[-1].kind=="min-size" and sum(g.kind=="min-size" for g in result)==1, "unique final size required")
        return result

    def _references(self):
        reachable, edges = set(), []
        for kind,*args in self.rules:
            if kind in ("reach","root"):
                need(args[0] in self.hard or args[0] in self.aps, f"undeclared hard identity {args[0]}")
                reachable.add(args[0])
            if kind in ("direct","below"):
                a,b = (args[0],args[2]) if kind=="direct" else (args[1],args[0])
                need(a in self.hard and (b in self.hard or b in self.aps), f"invalid hard edge {a},{b}")
                if kind=="direct" and args[1]=="r":
                    need(OP[self.hard[a]] in BINARY, "unary r")
                edges.append((a,b))
        while True:
            extra = {b for a,b in edges if a in reachable} - reachable
            if not extra:
                break
            reachable.update(extra)
        if self.hard.keys()-reachable:
            raise Unsupported(f"unreachable hard identities at program end: {self.hard.keys()-reachable}")

    def _derive(self):
        """Instantiate finite Horn clauses over real origins. Z3 keeps every guard."""
        implications = []
        def add(rule, target, *parents, at=-1):
            implications.append((target,rule,list(parents),at))
        for domain in ("DAGNode","Literal","RootClosure"):
            add("BASE","A:"+domain)
        add("BASE","P:")
        names = {Domain.WHOLE:"RootClosure",Domain.OPS:"NonLiteral",
                 Domain.ARG:"GlobalBody",Domain.HOLES:"ResponseHoles"}
        for key,label in self.hard.items():
            add("EXIST","A:"+label,"N:"+key,at=self.index[self.declarations[key]])
        for j,(kind,*args) in enumerate(self.rules):
            if j<len(self.origins):
                origin = self.origins[j]
                i = self.index[origin["start"]]
                ctx = origin["scope"]
            elif kind=="direct":
                i = self.index[self.declarations["G0"]]
            else:
                i = self.index[self.origins[[row[0] for row in self.rules].index("and12")]["start"]]
            if kind=="when":
                _,kind,*args = args
            if kind in ("count","root_kind"):
                key = f"C:{i}"
                if ctx:
                    d = ctx["domain"]
                    add("LIFT",key,"A:"+names.get(d,d.value),at=i)
                else:
                    add("SOURCE",key,at=i)
                if kind=="root_kind":
                    add("ROOT","T::"+args[0],key,at=i)
                elif args[1]==">" or (args[1] in ("=",">=") and args[2]):
                    add("EXIST","A:"+args[0],key,at=i)
            elif kind in ("root","reach"):
                add("SEED","N:"+args[0],at=i)
                if kind=="root" and args[0] in self.hard:
                    add("ROOT","T::"+self.hard[args[0]],"N:"+args[0],at=i)
            elif kind=="direct":
                add("EDGE","N:"+args[2],"N:"+args[0],at=i)
            elif kind=="below":
                add("EDGE","N:"+args[0],"N:"+args[1],at=i)
            elif kind=="imp":
                add("TYPE","T:L:Imply","P:L",at=i)
            elif kind=="future":
                add("TYPE","T:LR:F","P:LR",at=i)
        for op in self.task.operators:
            label = FULL[op]
            add("LEFT","P:L","A:"+label)
            for path in ("","L","LR"):
                concrete = f"T:{path}:{label}"
                add("EXIST","A:"+label,concrete)
                add("PATH","P:"+path+"L",concrete)
                if path=="L" and op in BINARY:
                    add("PATH","P:LR",concrete)
        add("LEFT","A:NonLiteral","P:L")
        add("LEFT","A:GlobalBody","P:L")
        add("HOLES","A:ResponseHoles","P:LL")
        done = {}
        depth = 0
        while True:
            frozen = set(done)
            for f,rule,parents,at in implications:
                if f not in done and frozen.issuperset(parents):
                    done[f] = dict(id=f,fact=f,layer=depth,origin=at,parents=parents,rule=rule,scope="B")
            if len(done)==len(frozen):
                return list(done.values())
            depth += 1
