"""R5 reference reader. No solver, production module or fixture imports."""
import hashlib
import itertools as it
import json
import re
from collections import Counter
from pathlib import Path

OPS = dict(zip("! F G X & | -> U prop".split(), "Neg F G X And Or Imply Until prop".split()))
UNARY = set("Neg F G X".split())
BINARY = set("And Or Imply Until".split())
KEYS = set("""abstract all and assert as but check disjoint disj else enum exactly exhaustive exh expect
extends soft fact for fun iden iff implies Int int in let lone module none not no softno one open or
partition part pred private run seq set sig some maxsome minsome String sum this univ true false""".split())
BUILTIN = {"childrenOf", "desc", "childrenAndSelfOf", "subNodes", "ancestorsOf",
           "ancestorsAndSelfOf", "subDAG"}
GOALS = {"minsome", "maxsome", "softno"}
MULT = {"some", "one", "lone", "no"}
ID = r"[A-Za-z_][A-Za-z_0-9']*"
WS = " \n\t\r\f\v"


class Invalid(ValueError):
    pass


class Outside(Invalid):
    pass


def check(truth, *why):
    if not truth:
        raise Invalid(*why)


def unique(items):
    result = dict(items)
    check(len(result) == len(items), "duplicate key")
    return result


def decimal(s):
    check(re.fullmatch("[0-9]+", s), "natural", s)
    if len(s.lstrip("0"))>4096: raise OverflowError("decimal capacity")
    n = 0
    for c in s:
        n = n * 10 + ord(c) - 48
    return n


def sha(data):
    return hashlib.sha256(data).hexdigest()


def envelope_fields(envelope):
    a = json.loads(envelope.decode("utf8"), object_pairs_hook=unique,
                   parse_int=lambda t: -decimal(t[1:]) if t[0]=="-" else decimal(t),
                   parse_constant=lambda x: check(False, x))
    json.dumps(a, ensure_ascii=False).encode()
    check(type(a) is dict and {"trace", "schema", "B"} <= a.keys() <=
          {"schema", "B", "trace", "optional", "objectives"}, "keys")
    check("objectives" not in a or type(a["objectives"]) is list and a["objectives"],"objectives")
    check(type(a["schema"]) is int and a["schema"] == 1 and type(a["B"]) is int and
          a["B"] >= 1 and type(a["trace"]) is str, "envelope")
    check("\x00" not in a["trace"],"trace path")
    return a


def inputs(envelope, data):
    a = envelope_fields(envelope)
    parts = data.decode().split("---", 5)
    check(len(parts) >= 4, "fields")
    traces, n = [], None
    for sign, group in zip([True, False], parts):
        for line in re.split(r"\r\n?|\n", group):
            if not line.strip(WS):
                continue
            states, _, suffix = line.partition("::")
            mat = []
            for state in states.split(";"):
                bits = [x.strip(WS) for x in state.split(",")]
                check(all(x in ("0", "1") for x in bits), "bit")
                n = n or len(bits)
                mat.append("".join(bits)[:n].ljust(n, "0"))
            suffix = re.sub(r"\[[^]]*\]$", "", suffix.strip(WS)).strip(WS)
            j = decimal(suffix or "0")
            check(j <= len(mat), "loop")
            traces.append([sign, min(j, len(mat)-1), mat])
    check(traces, "empty sample")
    ops = [x.strip(WS) for x in parts[2].split(",")]
    check(len(set(ops)) == len(ops) and set(ops) <= OPS.keys(), "operators")
    field = parts[3].strip(WS)
    if field.startswith("[") and field.endswith("]"):
        q = decimal(field[1:-1])
    else:
        d = decimal(field)
        if d > 4096:
            raise OverflowError("depth")
        q = 2**d-1
    check(n + q == a["B"], "nominal budget")
    expr = parts[5] if len(parts) > 5 else ""
    return dict(n=n, q=q, B=a["B"], budget=field, traces=traces,
                ops=sorted(OPS[o] for o in ops if o != "prop"),
                optional=a.get("optional", {}), objectives=a.get("objectives", []),
                sourceHash=sha(data), requestHash=sha(envelope)), expr


def scan(data, expr):
    pre = data.decode()[:len(data.decode())-len(expr)]
    tokens, spans = [], []
    b, c, w = len(pre.encode()), len(pre), len(pre.encode("utf-16-le"))//2
    pattern = re.compile(r"[ \t\r\n\v\f]+|//[^\r\n]*|--[^\r\n]*|/\*.*?\*/|" + ID +
                         r"|[0-9]+|<=>|=>|!=|<=|=<|>=|&&|\|\||->|<:|:>|[!#.{}[\](),:=|><+*&~^-]", re.S)
    i = 0
    while i < len(expr):
        m = pattern.match(expr, i)
        check(m, "token", b)
        s = m[0]
        b1, c1, w1 = b+len(s.encode()), c+len(s), w+len(s.encode("utf-16-le"))//2
        if s[0] not in WS and not s.startswith(("//", "--", "/*")):
            spans.append([b, b1, c, c1, w, w1])
            tokens.append(s)
        i = m.end()
        b, c, w = b1, c1, w1
    return tokens, spans


class Grammar:
    # Left-fold each binary stratum explicitly, keeping only operator origins.
    def __init__(self, seq):
        self.s, self.i = seq, 0

    def at(self, offset=0):
        return self.s[self.i+offset] if self.i+offset < len(self.s) else ""

    def take(self, word=None):
        t = self.at()
        check(t and (not word or word == t), "expected", word, self.i, t)
        self.i += 1
        return t

    def eat(self, word):
        if self.at() == word:
            self.take()
            return True
        return False

    def name(self):
        t = self.take()
        check(re.fullmatch(ID, t) and t not in KEYS, "identifier", t)
        return t

    def names(self):
        ids = []
        while True:
            ids.append(self.i)
            self.name()
            if not self.eat(","):
                return ids

    def rank(self):
        if not self.eat("["):
            return 0
        p = decimal(self.take())
        self.take("]")
        return p

    def groups(self):
        groups = []
        while True:
            disj = self.eat("disj") or self.eat("disjoint")
            names = self.names()
            self.take(":")
            mod = self.take() if self.at() in ("one", "set") else ""
            groups.append([names, disj, mod, self.expr()])
            if not self.eat(","):
                return groups

    def binding(self):
        a = int(self.at() in ("disj", "disjoint"))
        while self.at(a+1) == ",":
            a += 2
        return self.at(a+1) == ":"

    def block(self):
        self.take("{")
        a = self.expr()
        while not self.eat("}"):
            a = ["and", self.i, a, self.expr()]
        return a

    def expr(self):
        return self.binary(self.equiv, ("or", "||"))

    def equiv(self):
        return self.binary(self.implies, ("iff", "<=>"))

    def implies(self):
        a = self.binary(self.neg, ("and", "&&"))
        if self.at() in ("implies", "=>"):
            i = self.i
            self.take()
            a = ["implies", i, a, self.implies()]
            if self.eat("else"):
                a = ["if", i, a[2], a[3], self.implies()]
        return a

    def neg(self):
        if self.at() in ("not", "!"):
            i = self.i
            self.take()
            return ["not", i, self.neg()]
        return self.binary(self.multiplicity, ("in", "=", "!=", "<", "<=", "=<", ">", ">=", "!", "not"))

    def binary(self, child, ops):
        x = child()
        while self.at() in ops:
            if self.at() in ("!","not") and self.at(1)!="in": break
            i = self.i
            op = self.take()
            if op in ("!", "not"):
                self.take("in")
                op = "notin"
            key = {"&&":"and", "||":"or", "<=>":"iff", "=<":"<="}.get(op, op)
            # A negated Boolean operand opens its own comparison chain.
            # A bare RHS stays at the next stratum (left associativity).
            negated = op in ("=", "!=") and self.at() in ("not", "!")
            x = [key, i, x, self.neg() if negated else child()]
        return x

    def multiplicity(self):
        i = self.i
        op = self.at()
        if op in GOALS:
            self.take()
            return [op, i, self.rank(), self.union()]
        if op in MULT or op == "all":
            self.take()
            if self.binding():
                groups = self.groups()
                body = self.expr() if self.eat("|") else self.block()
                return ["q"+op, i, groups, body]
            check(op != "all", "all without declaration")
            return [op, i, self.union()]
        return self.union()

    def union(self):
        return self.binary(self.count, ("+", "-"))

    def count(self):
        i = self.i
        if self.eat("#"):
            return ["#", i, self.count()]
        return self.binary(self.arrow, ("&",))

    def arrow(self):
        a = self.binary(self.ranges, ("<:",))
        i = self.i
        return ["->", i, a, self.arrow()] if self.eat("->") else a

    def ranges(self):
        return self.binary(self.join, (":>",))

    def join(self):
        return self.binary(self.atom, (".",))

    def atom(self):
        i = self.i
        op = self.take()
        if op in ("^", "*", "~"):
            return [op, i, self.atom()]
        if op == "(":
            x = self.expr()
            self.take(")")
            return x
        if op == "{":
            if self.binding():
                g = self.groups()
                self.take("|")
                x = self.expr()
                self.take("}")
                return ["set", i, g, x]
            self.i -= 1
            return self.block()
        if op.isdecimal():
            return ["num", i, op]
        check(re.fullmatch(ID, op) and op not in GOALS|MULT|{"all","not"}, "atom", op)
        if self.eat("["):
            args = []
            if not self.eat("]"):
                args.append(self.expr())
                while self.eat(","):
                    args.append(self.expr())
                self.take("]")
            return ["call", i, op, args]
        return ["id", i, op]

    def module(self):
        facts, names, defs = [], {}, {}
        while self.at():
            i = self.i
            op = self.take()
            if op == "one":
                self.take("sig")
                ids = self.names()
                self.take("extends")
                parent = self.name()
                self.take("{")
                self.take("}")
                shared = self.block() if self.at() == "{" else None
                for j in ids:
                    name = self.s[j]
                    check(name not in names, "duplicate")
                    names[name] = [j, parent]
                    if shared:
                        facts.append([i, None, name, shared])
            elif op in ("fact", "soft"):
                rank = None
                if op == "soft":
                    rank = self.rank()
                    self.take("fact")
                if self.at() != "{":
                    self.name()
                facts.append([i, rank, "", self.block()])
            elif op in ("pred", "fun"):
                name = self.name()
                check(name not in defs, "duplicate")
                self.take("[")
                g = [] if self.at() == "]" else self.groups()
                self.take("]")
                result = []
                if op == "fun":
                    self.take(":")
                    if self.at() in ("set", "one"):
                        self.take()
                    result.append(self.name())
                    while self.eat("->"):
                        result.append(self.name())
                defs[name] = [i, g, result, self.block()]
            elif op in ("open", "module", "run", "sig", "abstract", "assert", "lone", "some"):
                raise Outside(op)
            else:
                raise Invalid("declaration", op)
        return dict(names=names, defs=defs, facts=facts)


def declaration_types(p):
    types, bases = {}, {}
    for name in p["names"]:
        t = v = name
        path = set()
        while v in p["names"]:
            check(v not in path, "cyclic signatures")
            path.add(v)
            t, v = v, p["names"][v][1]
        check(v in p["ops"], "declaration type", v)
        types[name], bases[name] = v, t
    return types, bases


def validate(p):
    """Check even unused expressions. Sort 0 = truth, -1 = Int, j>0 = j-tuples."""
    types, bases = declaration_types(p)
    optional = p["optional"]
    check(type(optional) is dict and type(p["objectives"]) is list, "metadata")
    check(all(isinstance(k,str) and re.fullmatch(ID,k) and t in p["ops"] for k,t in optional.items()), "optional")
    labels = {"DAGNode", "Literal", *p["ops"]}
    aps = {f"x{i}" for i in range(p["n"])}
    top = labels | aps | {"root", "l", "r"} | BUILTIN | KEYS | UNARY | BINARY
    for table in (types, p["defs"], optional):
        check(not (top & table.keys()) and not any(re.fullmatch(r"x\d+", n) for n in table), "name collision")
        top.update(table)
    for obj in p["objectives"]:
        check(type(obj) is dict, "goal")
        k = obj["kind"]
        if k == "min-size":
            check(len(obj) == 1, k)
        elif k in ("max-count", "min-count"):
            check(len(obj) == 2 and obj["op"] in p["ops"], k)
        else:
            check(k in ("retain-ports", "retain-pairs") and len(obj)==2 and type(obj["items"]) is list, k)
            ports = {}
            for item in obj["items"]:
                check(type(item) is list and len(item)==2+(k=="retain-ports"), k)
                a, b = item[0], item[-1]
                ty = (types|optional).get(a)
                check(ty and b in set(types)|set(optional)|aps, "endpoint")
                if k=="retain-ports":
                    role = item[1]
                    physical = (bases.get(a,a),role)
                    target = bases.get(b,b)
                    check(role in (["C"] if ty in UNARY else ["L","R"]) and
                          ports.setdefault(physical,target)==target, "port")
    visiting, functions, bindings = set(), {}, {}

    # A missing upper endpoint denotes a family of admissible empty
    # relation sorts. Intersect it with each matching occurrence.
    def interval(t):
        return (t,t) if type(t) is int else t

    def least(t):
        return interval(t)[0]

    def intersect(x,y):
        a,b=interval(x)
        u,v=interval(y)
        low=max(a,u)
        ends=[i for i in (b,v) if i is not None]
        if not ends: return (low,None)
        check(low==min(ends),"incompatible sorts")
        return low

    def group(gs, ctx, formal=False):
        env = ctx.copy()
        seen, args = set(), []
        for ids, _, mod, dom in gs:
            a = least(infer(dom, env))
            check(a>0, "domain")
            if not formal and (a!=1 or mod=="set"):
                raise Outside("relation quantifier")
            for j in ids:
                name = p["tokens"][j]
                check(name not in seen, "duplicate local")
                env[name] = (j, a)
                seen.add(name)
                args.append(a)
        return env, args

    def function(k):
        if k in visiting:
            raise Outside("recursion")
        if k not in functions:
            visiting.add(k)
            _, gs, res, body = p["defs"][k]
            env, args = group(gs, {}, True)
            check(set(res) <= (labels|types.keys()) and intersect(len(res),infer(body,env))==len(res), "return type")
            functions[k] = (args, len(res))
            visiting.remove(k)
        return functions[k]

    def infer(x, ctx, enabled=False):
        op, i, a, *tail = x
        if op=="id":
            if a in ctx:
                key=str(i) if a!="this" else "/".join(("this",str(ctx[a][0]),str(i)))
                bindings[key] = ctx[a][0]
                return ctx[a][1]
            if a in ("true","false"):
                return 0
            if "this" in ctx and a in ("l","r"):
                return 1
            if a in ("l","r","iden"):
                return 2
            if a=="none": return (1,None)
            if a not in types and a in ("Trace","valuation","lasso","univ","LearnedLTL","SeqIdx"):
                raise Outside(a)
            check(a in labels|aps|types.keys()|{"root","none"}, "reference", a)
            return 1
        if op=="num":
            return -1
        if op=="call":
            if a in BUILTIN:
                check(len(x[3])==1,"helper arity")
                intersect(1,infer(x[3][0],ctx))
                return 2 if a=="subDAG" else 1
            check(a in p["defs"],"call")
            parameters,result = function(a)
            check(len(x[3])==len(parameters),"call arity")
            for expected,actual in zip(parameters,x[3]):
                intersect(expected,infer(actual,ctx))
            return result
        if op=="set" or op.startswith("q"):
            env, args = group(a,ctx)
            check(infer(x[3],env,enabled and op=="qall")==0, "predicate")
            return len(args) if op=="set" else 0
        if op in GOALS:
            if not enabled:
                raise Outside("unguarded score")
            check(least(infer(x[3],ctx))>0, "objective")
            return 0
        l = infer(a,ctx,enabled and op=="and")
        if op in MULT|{"#"}:
            check(least(l)>0, op)
            return -1 if op=="#" else 0
        if op=="not":
            check(l==0, op)
            return 0
        if op in ("^","*","~"):
            return intersect(2,l)
        r = infer(x[3],{k:v for k,v in ctx.items() if k!="this"} if op=="." and x[3][0]=="id" and x[3][2] in ("l","r") else ctx,enabled and op in ("and","if","implies"))
        if op=="if":
            check(l==0,op)
            return intersect(infer(x[4],ctx,enabled),r)
        if op in ("and","or","iff","implies"):
            check(l==r==0, op)
            return 0
        if op in ("<",">","<=",">="):
            check(l==r==-1, op)
            return 0
        if op in ("<:",":>"):
            dom,relation=(l,r) if op=="<:" else (r,l)
            intersect(1,dom)
            return intersect(relation,(2,None))
        if op in ("->","."):
            l,r=least(l),least(r)
            check(l>0 and r>0 and (op!="." or l+r>2), op)
            return l+r-2*(op==".")
        sort=intersect(l,r)
        check(least(sort)>0 or op in ("=","!="), "sort", i)
        return sort if op in ("+","-","&") else 0

    for f in p["defs"]:
        function(f)
    for _, rank, owner, expr in p["facts"]:
        env = {"this": (p["names"][owner][0],1)} if owner else {}
        check(infer(expr,env,rank is None)==0, "fact")
    return bindings


def read_bytes(envelope, data):
    try:
        p, expr = inputs(envelope, data)
        p["tokens"], p["spans"] = scan(data, expr)
        p.update(Grammar(p["tokens"]).module())
        p["bindings"] = validate(p)
        return p
    except (KeyError,TypeError,UnicodeError,json.JSONDecodeError) as exc:
        raise Invalid("malformed source",str(exc)) from exc


def read(request):
    raw = Path(request).read_bytes()
    return read_bytes(raw, (Path(request).parent/envelope_fields(raw)["trace"]).read_bytes())


def scope(p, s):
    n = p["n"]
    child = max(0, s-n) if len(p["ops"])==1 else s
    types, bases = declaration_types(p)
    mandatory = Counter(types[k] for k in set(bases.values()))
    return max(s, n+sum(mandatory.values())), {o:max(mandatory[o],child) for o in p["ops"]}


def close(relation):
    reached = set(relation)
    while True:
        larger = reached | {(i,k) for i,j in reached for h,k in relation if j==h}
        if reached == larger:
            return reached
        reached = larger


def within(x):
    return (x+8)%16-8


def conjuncts(expr):
    if expr[0]=="and":
        yield from conjuncts(expr[2])
        yield from conjuncts(expr[3])
    else:
        yield expr


def interpret(p, nodes, root, names, mode="atlas-release", default=True):
    size = len(nodes)
    whole = set(range(size))
    l = {(i, a[0]) for i, (_,a) in enumerate(nodes) if a}
    r = {(i, a[1]) for i, (_,a) in enumerate(nodes) if len(a)>1}
    e = l|r
    diag = {(v,v) for v in whole}
    transitive = close(e)
    check(not diag & transitive, "cycle")
    reach = {j for i,j in transitive | diag if i==root}
    edges = {(i,j) for i,j in e if i in reach}
    ap = {i for i,(o,_) in enumerate(nodes) if o not in UNARY|BINARY}
    binaries = {i for i,(_,args) in enumerate(nodes) if len(args)==2}
    for pool, relation in [(whole,e),(reach,edges)]:
        check(len(relation)==sum(len(set(nodes[i][1])) for i in pool), "edge identity")
    def single(pool):
        return {(i,) for i in pool}
    values = {"root": {(root,)}, "none": set(), "iden":diag, "l":l, "r":r, "true":True, "false":False,
              "DAGNode":single(whole), "Literal":single(ap)}
    for t in p["ops"]:
        values[t] = {(i,) for i,(o,_) in enumerate(nodes) if o==t}
    values.update({nodes[i][0]:{(i,)} for i in ap})
    values.update({k:{(v,)} for k,v in names.items() if v is not None})
    scores = {}

    def credit(key, rank, direction, measure):
        row = scores.setdefault(key,[rank, direction, 0])
        row[2] += measure

    def terms(x):
        if x[0] in GOALS:
            credit(("source",x[1],owner),x[2],1 if x[0]=="maxsome" else -1,0)
        elif x[0] in ("and","implies","if"):
            for y in x[2 if x[0]=="and" else 3:]:
                terms(y)
        elif x[0]=="qall":
            terms(x[3])

    def choices(groups,env,owner,seen=()):
        if not groups:
            yield env,seen
            return
        ids,d,_,domain = groups[0]
        items = evaluate(domain,env,owner)
        for selected in it.product(items,repeat=len(ids)):
            if not d or len(set(selected))==len(ids):
                sub = env|{p["tokens"][j]:{v} for j,v in zip(ids,selected)}
                yield from choices(groups[1:],sub,owner,seen+tuple(v[0] for v in selected))

    def evaluate(x, env, owner):
        op, i, a, *rest = x
        def go(y):
            return evaluate(y,env,owner)
        if op=="id":
            if a in env:
                return env[a]
            if owner:
                if a=="this":
                    return values[owner]
                if a in ("l","r"):
                    return {(j,) for u,j in values[a] if (u,) in values[owner]}
            return values[a]
        if op=="num":
            residue=0
            for digit in a: residue=(10*residue+int(digit))%16
            return within(residue)
        if op in GOALS:
            count = len(go(x[3]))
            credit(("source",i,owner),a,1 if op=="maxsome" else -1,count)
            return bool(count or op=="softno")
        if op=="call":
            args = list(map(go,x[3]))
            if a in BUILTIN:
                paths = transitive if a in ("childrenOf","desc","ancestorsOf") else transitive|diag
                if a.startswith("ancestors"):
                    paths = {(j,k) for k,j in paths}
                dst = {(j,) for u,j in paths if (u,) in args[0]}
                return {(u,j) for u,j in e if (u,) in dst} if a=="subDAG" else dst
            _,formals,_,body = p["defs"][a]
            return evaluate(body,dict(zip((p["tokens"][j] for g in formals for j in g[0]),args)), "")
        def mult(test,count):
            return {"no":count==0,"one":count==1,"some":count>0,"lone":count<=1}[test]
        if op=="set" or op.startswith("q"):
            rows = [(v,evaluate(x[3],ct,owner)) for ct,v in choices(a,env,owner)]
            if op=="set":
                return {v for v,yes in rows if yes}
            count = sum(yes for v,yes in rows)
            return count==len(rows) if op=="qall" else mult(op[1:],count)
        b = go(a)
        if op=="not":
            return not b
        if op in MULT:
            return mult(op,len(b))
        if op=="#":
            return within(len(b))
        if op=="~":
            return {(v,u) for u,v in b}
        if op in ("^","*"):
            return close(b) | (diag if op=="*" else set())
        if op=="if":
            return go(x[3] if b else x[4])
        if op=="implies":
            return not b or go(x[3])
        c = evaluate(x[3],env,"") if op=="." and x[3][0]=="id" and x[3][2] in ("l","r") else go(x[3])
        if op in ("in","notin"):
            return (b<=c)==(op=="in")
        if op in ("=","!=","<",">","<=",">=","iff"):
            return {"=":b==c,"!=":b!=c,"<":b<c,">":b>c,"<=":b<=c,">=":b>=c,"iff":b==c}[op]
        if op=="and": return b and c
        if op=="or": return b or c
        if op=="+": return b|c
        if op=="-": return b-c
        if op=="&": return b&c
        if op=="->": return {u+v for u in b for v in c}
        if op==".": return {u[:-1]+v[1:] for u in b for v in c if u[-1]==v[0]}
        if op=="<:": return {v for v in c if (v[0],) in b}
        if op==":>": return {v for v in b if (v[-1],) in c}
        raise Invalid(op)

    hard = True
    for idx, rank, owner, src in p["facts"]:
        if rank is None:
            terms(src)
            hard &= evaluate(src,{},owner)
        else:
            for k,y in enumerate(conjuncts(src)):
                credit(("soft",idx,k),rank,1,int(evaluate(y,{},owner)))
    if default:
        hard &= bool(e or mode=="atlas-paper-cost")
        credit("default",0,-1,len(e))
    high = max([v[0] for v in scores.values()]+[0])
    for k,goal in enumerate(reversed(p["objectives"]),1):
        kind = goal["kind"]
        if kind=="min-size": m=size
        elif kind.endswith("count"): m=len(values[goal["op"]])
        else:
            # Deliberately use *concrete node ids*, independently of the
            # symbolic compiler's syntactic singleton normalisation.
            hits=set()
            for z in goal["items"]:
                src = names.get(z[0])
                dst = names.get(z[-1],int(z[-1][1:]) if re.fullmatch(r"x\d+",z[-1]) else None)
                if (src,dst) not in edges: continue
                if len(z)==2: hits.add((src,dst))
                elif (src,dst) in (r if z[1]=="R" else l): hits.add((src,z[1],dst))
            m=len(hits)
        credit(("json",k),high+k,-1 if kind.startswith("min") else 1,m)
    vector, directions = [], []
    for pr in sorted({v[0] for v in scores.values()},reverse=True):
        group = [v for v in scores.values() if v[0]==pr]
        d = max(v[1] for v in group)
        vector.append(sum(d*v[1]*v[2] for v in group))
        directions.append("MAX" if d==1 else "MIN")
    fields = dict(Vall=size,Vreach=len(reach),Eall=len(e),Ereach=len(edges),
                  APdeclared=len(ap),APused=len(ap&reach),operatorAll=size-len(ap),
                  operatorReach=len(reach-ap),binaryAll=len(binaries),binaryReach=len(binaries&reach))
    return dict(structural=hard,objective=vector,directions=directions,components=list(scores.values()),
                mask=[i in reach for i in range(size)],**fields)


def samples(p, nodes, root):
    labels = []
    for positive, j, rows in p["traces"]:
        size = len(rows)
        suc = [*range(1,size), j]
        future = []
        for start in range(size):
            route = []
            while start not in route:
                route.append(start)
                start = suc[start]
            future.append(route)
        values = {}
        def table(id):
            if id in values:
                return values[id]
            op, args = nodes[id]
            args = list(map(table,args))
            if op.startswith("x"):
                ans = [s[int(op[1:])]=="1" for s in rows]
            elif op=="Until":
                def until(path):
                    for h in path:
                        if args[1][h]:
                            return True
                        if not args[0][h]:
                            break
                    return False
                ans = list(map(until,future))
            elif op in ("G","F"):
                ans = [(all if op=="G" else any)(args[0][h] for h in path) for path in future]
            elif op=="X":
                ans = [args[0][h] for h in suc]
            elif op=="Neg":
                ans = [not b for b in args[0]]
            else:
                ans = [{"Or":a or b,"And":a and b,"Imply":not a or b}[op] for a,b in zip(*args)]
            values[id] = ans
            return ans
        labels.append(table(root)[0] == positive)
        for i in range(len(nodes)):
            table(i)
    return labels


def verify_graph(p, s, graph, mode="atlas-release", default=True):
    check(type(graph) is dict and set(graph)=={"nodes","root","names"},"graph schema")
    nodes, root, eta = graph["nodes"],graph["root"],graph["names"]
    check(type(nodes) is list and type(eta) is dict and
          all(type(u) is list and len(u)==2 and type(u[1]) is list for u in nodes),"node schema")
    types, bases = declaration_types(p)
    n = p["n"]
    B, caps = scope(p,s)
    check(n<=len(nodes)<=B and type(root) is int and 0<=root<len(nodes), "scope")
    check(set(eta)==types.keys()|p["optional"].keys(), "binding keys")
    for i,(label,args) in enumerate(nodes):
        if i<n:
            check(label==f"x{i}" and not args, "literal")
        else:
            check(label in caps and len(args)==1+(label in BINARY) and
                  all(type(k) is int and 0<=k<len(nodes) for k in args), "arity")
            caps[label]-=1
            check(caps[label]>=0,"child bound")
    used = {}
    for name,t in (types|p["optional"]).items():
        k = eta[name]
        if k is None and name in p["optional"]:
            continue
        check(type(k) is int and 0<=k<len(nodes) and nodes[k][0]==t, "type")
        check(used.setdefault(k,bases.get(name,name))==bases.get(name,name), "disjoint")
        if name in types:
            check(k==eta[bases[name]], "inheritance")
    for name,(_,parent) in p["names"].items():
        if parent in types:
            check(sum(t==parent for _,t in p["names"].values())==1,"sibling")
    result = interpret(p,nodes,root,eta,mode,default)
    result["samples"] = samples(p,nodes,root)
    return result


def enumerate_graphs(p,s):
    """No semantic pruning. Number APs first, overgenerate topological isomorphisms."""
    types,bases = declaration_types(p)
    B, caps = scope(p,s)
    if any(v in types and sum(t==v for _,t in p["names"].values())>1 for _,v in p["names"].values()):
        return
    nodes = [[f"x{i}",[]] for i in range(p["n"])]
    bind = list(dict.fromkeys(bases.values())) + list(p["optional"])
    def grow():
        opts = [[i for i,(op,_) in enumerate(nodes) if op==(types|p["optional"])[k]]+
                ([None] if k in p["optional"] else []) for k in bind]
        for chosen in it.product(*opts):
            if len(set(chosen)-{None}) != len(chosen)-chosen.count(None):
                continue
            eta = dict(zip(bind,chosen))
            eta.update({a:eta[b] for a,b in bases.items()})
            for root in range(len(nodes)):
                yield dict(nodes=nodes[:],root=root,names=eta)
        if len(nodes)<B:
            for op in p["ops"]:
                if caps[op]:
                    caps[op]-=1
                    for args in it.product(range(len(nodes)),repeat=1+(op in BINARY)):
                        nodes.append([op,list(args)])
                        yield from grow()
                        nodes.pop()
                    caps[op]+=1
    yield from grow()


def gains(obj, directions):
    return tuple(x if d=="MAX" else -x for x,d in zip(obj,directions,strict=True))


def truth(p,s,mode="atlas-release",default=True):
    stats = Counter()
    feasible = []
    for g in enumerate_graphs(p,s):
        z = interpret(p,g["nodes"],g["root"],g["names"],mode,default)
        passed = all(samples(p,g["nodes"],g["root"]))
        stats[f'{int(z["structural"])}{int(passed)}']+=1
        if z["structural"] and passed:
            feasible.append((z["binaryReach"],gains(z["objective"],z["directions"]),z["objective"],g))
    return feasible,dict(stats)


def optimum(pool,b):
    return max((row for row in pool if row[0]<=b),key=lambda r:r[1],default=(None,)*4)[2]
