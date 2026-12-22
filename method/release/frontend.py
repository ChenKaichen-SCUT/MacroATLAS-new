"""Validated trace transport and Pratt parser for the graph language (P01)."""
from hashlib import sha256
import json
import re
from pathlib import Path

UNARY = ("Neg","X","F","G")
BINARY = ("And","Or","Imply","Until")
SYMBOLS = dict(zip(("!","X","F","G","&","|","->","U"), UNARY+BINARY))
RESERVED = frozenset("""
all none some disjoint disj and or not no one lone iff implies else as
sig abstract extends set in Int int fact module open for run check expect assert
exhaustive exh exactly but enum fun pred let iden univ seq sum String this
partition part private soft minsome maxsome softno true false
""".split())
HELPERS = {"subDAG":2,"subNodes":1,"desc":1,"childrenOf":1,"ancestorsOf":1,
           "childrenAndSelfOf":1,"ancestorsAndSelfOf":1}
OBJECTIVE = ("minsome","maxsome","softno")
QUANT = ("some","no","one","lone","all")
NAME = r"[a-zA-Z_][a-zA-Z_0-9']*"
TOKEN = re.compile(r"[ \r\t\n\f\v]+|(?:--|//)[^\r\n]*|/\*[\s\S]*?\*/|[0-9]+|"+NAME+
                   r"|<=>|<=|>=|=>|=<|<:|:>|!=|->|&&|\|\||[|:=<>&.()+*!#^~,\[\]{}-]")
WS = "\t\r\n \f\v"


class Rejected(ValueError):
    def __init__(self, reason, unsupported=False):
        super().__init__(str(reason))
        self.status = "UNSUPPORTED" if unsupported else "INVALID_INPUT"


def require(ok, reason):
    if not ok:
        raise Rejected(reason)


def distinct(items):
    result = {}
    for key,value in items:
        require(key not in result, "duplicate JSON member "+ascii(key))
        result[key] = value
    return result


def number(word):
    require(re.fullmatch("[0-9]+",word), "bad natural")
    word = word.lstrip("0") or "0"
    if len(word)>4096:
        raise OverflowError("numeric capacity")
    return int(word)


def split(data):
    fields = data.decode("utf8").split("---",5)
    require(len(fields)>=4,"trace header")
    samples = []
    n = 0
    for index in range(2):
        for row in re.split("[\r\n]",fields[index]):
            if not row.strip(WS):
                continue
            text,_,tail = row.partition("::")
            suffix = re.fullmatch(r"([0-9]*)[ \t\f\v]*(?:\[[^]]*\])?",tail.strip(WS))
            require(suffix, "loop index")
            j = number(suffix[1] or "0")
            xs = []
            for state in text.split(";"):
                bits = [b.strip(WS) for b in state.split(",")]
                require(set(bits)<={"0","1"},"binary trace required")
                n = n or len(bits)
                xs.append(("".join(bits)+"0"*n)[:n])
            require(j<=len(xs),"loop after last state")
            samples.append([index==0,min(j,len(xs)-1),xs])
    require(n,"missing samples")
    alphabet = [s.strip(WS) for s in fields[2].split(",")]
    require(len(alphabet)==len(set(alphabet)) and set(alphabet)<=(SYMBOLS.keys()|{"prop"}),"operator list")
    budget = fields[3].strip(WS)
    if budget.startswith("[") and budget.endswith("]"):
        q = number(budget[1:-1])
    else:
        d = number(budget)
        if d>4096:
            raise OverflowError("depth capacity")
        q = (1<<d)-1
    prg = fields[5] if len(fields)>5 else ""
    before = data[:len(data)-len(prg.encode())].decode()
    b, offset, w = len(before.encode()), len(before), len(before.encode("utf-16le"))//2
    tokens, spans = [], []
    i = 0
    while i<len(prg):
        token = TOKEN.match(prg,i)
        require(token,f"unknown character at byte {b}")
        t = token[0]
        b2,w2 = b+len(t.encode()), w+sum(1+(ord(c)>65535) for c in t)
        if not (t.startswith(("//","--","/*")) or t.isspace()):
            tokens.append(t)
            spans.append([b,b2,offset+i,offset+token.end(),w,w2])
        b,w,i = b2,w2,token.end()
    return dict(traces=samples,n=n,budget=budget,q=q,B=q+n,
                ops=sorted(SYMBOLS[a] for a in alphabet if a!="prop"),
                spans=spans,tokens=tokens,sourceHash=sha256(data).hexdigest())


PRECEDENCE = {op:lev for lev,line in enumerate(["or","iff","implies","and","not",
              "in notin = != <= >= < >","+ -","#","&","->","<:",":>","."],1)
              for op in line.split()}
ALIASES = {"&&":"and","||":"or","=>":"implies","<=>":"iff","=<":"<="}


class Parser:
    def __init__(self, tokens):
        self.stream = tokens + [""]*3
        self.pos = 0

    @property
    def t(self):
        return self.stream[self.pos]

    def match(self, t):
        if self.t==t:
            self.pos+=1
            return True
        return False

    def pop(self, expected=None):
        i = self.pos
        require(self.t and (expected is None or self.t==expected),f"expected {expected} at token {i}")
        self.pos+=1
        return self.stream[i]

    def name(self):
        t = self.pop()
        require(re.fullmatch(NAME,t) and t not in RESERVED,"illegal name "+t)
        return t

    def head(self):
        arr = [self.pos]
        self.name()
        while self.match(","):
            arr.append(self.pos)
            self.name()
        return arr

    def rank(self):
        if self.match("["):
            v = number(self.pop())
            self.pop("]")
            return v
        return 0

    def begins(self):
        i=self.pos+int(self.t in ("disj","disjoint"))
        while self.stream[i+1]==",":
            i+=2
        return self.stream[i+1]==":"

    def bind(self):
        seq = []
        while True:
            dis = self.match("disj") or self.match("disjoint")
            ids = self.head()
            self.pop(":")
            typ = self.pop() if self.t in ("set","one") else ""
            seq.append([ids,dis,typ,self.expr()])
            if not self.match(","):
                return seq

    def expr(self, minimum=1, parent=None):
        i = self.pos
        w = self.pop()
        # Reject impossible direct operands before classifying anything
        # inside them. Delimited expressions reset the binding context.
        if w in ("not","!"):
            require(minimum<=5 or parent in ("=","!="),f"Boolean prefix at token {i}")
        if w in QUANT or w in OBJECTIVE:
            require(minimum<=7 and parent!="set-operand",f"multiplicity at token {i}")
        if w=="#":
            require(minimum<=8,f"cardinality at token {i}")
        if w in ("not","!","~","*","^","#"):
            op = "not" if w in ("!","not") else w
            left = [op,i,self.expr(PRECEDENCE.get(op,14))]
        elif w in OBJECTIVE:
            left = [w,i,self.rank(),self.expr(7,"set-operand")]
        elif w in QUANT:
            if self.begins():
                ds = self.bind()
                left = ["q"+w,i,ds,self.expr() if self.match("|") else self.block()]
            else:
                require(w!="all","missing binder")
                left = [w,i,self.expr(7,"set-operand")]
        elif w=="(":
            left = self.expr()
            self.pop(")")
        elif w=="{":
            if self.begins():
                ds = self.bind()
                self.pop("|")
                left = ["set",i,ds,self.expr()]
                self.pop("}")
            else:
                self.pos-=1
                left = self.block()
        elif w.isdigit():
            left = ["num",i,w]
        elif re.fullmatch(NAME,w):
            if self.match("["):
                args = []
                if self.t!="]":
                    args.append(self.expr())
                    while self.match(","):
                        args.append(self.expr())
                self.pop("]")
                left = ["call",i,w,args]
            else:
                left = ["id",i,w]
        else:
            raise Rejected(f"expression at token {i}")
        while True:
            op = ALIASES.get(self.t,self.t)
            # 'notin' is an internal tag, never a surface infix. The
            # identifier may begin the next implicit conjunct.
            if self.t=="notin":
                return left
            consumed=1
            if op in ("!","not"):
                if self.stream[self.pos+1]!="in":
                    break
                op="notin"
                consumed=2
            prec = 0 if op=="#" else PRECEDENCE.get(op,0)
            if prec<minimum:
                return left
            i = self.pos
            self.pos+=consumed
            right = self.expr(prec+int(op not in ("->","implies")),op)
            if op=="implies" and self.match("else"):
                left = ["if",i,left,right,self.expr(prec)]
            else:
                left = [op,i,left,right]
        return left

    def block(self):
        self.pop("{")
        seq = self.expr()
        while self.t!="}":
            seq = ["and",self.pos,seq,self.expr()]
        self.pop()
        return seq

    def parse(self):
        names,defs,facts = {},{},[]
        while self.t:
            i = self.pos
            if self.match("one"):
                self.pop("sig")
                group = self.head()
                self.pop("extends")
                ty = self.name()
                self.pop("{")
                self.pop("}")
                cond = self.block() if self.t=="{" else None
                for j in group:
                    nm = self.stream[j]
                    require(nm not in names,"duplicate singleton")
                    names[nm] = [j,ty]
                    if cond:
                        facts.append([i,None,nm,cond])
            elif self.t in ("soft","fact"):
                p = self.rank() if self.match("soft") else None
                self.pop("fact")
                if self.t!="{":
                    self.name()
                facts.append([i,p,"",self.block()])
            elif self.t in ("fun","pred"):
                fun = self.pop()=="fun"
                key = self.name()
                require(key not in defs,"function redeclaration")
                self.pop("[")
                params = self.bind() if self.t!="]" else []
                self.pop("]")
                types = []
                if fun:
                    self.pop(":")
                    if self.t in ("set","one"):
                        self.pop()
                    types.append(self.name())
                    while self.match("->"):
                        types.append(self.name())
                defs[key] = [i,params,types,self.block()]
            else:
                raise Rejected("declaration "+self.t,self.t in
                               ("open","module","run","sig","abstract","assert","lone","some"))
        return dict(names=names,defs=defs,facts=facts)


def identities(p):
    types, direct = {}, {}
    def resolve(name,seen):
        require(name not in seen,"cyclic signature")
        parent = p["names"][name][1]
        if parent in p["ops"]:
            return parent,name
        require(parent in p["names"],"unknown parent "+parent)
        return resolve(parent,seen|{name})
    for name in p["names"]:
        types[name],direct[name] = resolve(name,set())
    return types,direct


class Empty:
    """Unresolved positive arity. A restriction needs at least two columns."""
    def __init__(self, minimum=1):
        self.minimum=minimum


def arity(t):
    return t.minimum if isinstance(t,Empty) else t


def match_sort(a,b):
    if isinstance(a,Empty) and isinstance(b,Empty):
        return Empty(max(a.minimum,b.minimum))
    if isinstance(b,Empty):
        a,b=b,a
    require(b>=a.minimum if isinstance(a,Empty) else a==b,"type mismatch")
    return b


class Types:
    def __init__(self,p):
        self.p = p
        self.refs = {}
        self.calls = {}
        self.pending = set()
        self.labels = {"DAGNode","Literal",*p["ops"]}
        self.aps = {f"x{i}" for i in range(p["n"])}
        self.ids = self.labels | self.aps | {"root"} | p["names"].keys()
        known = self.labels | self.aps | {"root","l","r",*HELPERS,*RESERVED,*UNARY,*BINARY}
        for d in (p["names"],p["optional"],p["defs"]):
            require(isinstance(d,dict),"declarations")
            for name in d:
                require(re.fullmatch(NAME,name) and name not in known and
                        not re.fullmatch("x[0-9]+",name),"duplicate or reserved "+name)
                known.add(name)
        for name in p["defs"]:
            self.signature(name)
        for _,priority,owner,tree in p["facts"]:
            env = {"this":(1,p["names"][owner][0])} if owner else {}
            require(self.visit(tree,env,priority is None)==0,"fact sort")

    def domains(self,groups,ctx,formal=False):
        sub = ctx.copy()
        used,ts = set(),[]
        for names,_,mode,domain in groups:
            sort = arity(self.visit(domain,sub))
            require(sort>0,"set domain")
            if not formal and (sort!=1 or mode=="set"):
                raise Rejected("higher order binding",True)
            for j in names:
                key = self.p["tokens"][j]
                require(key not in used,"repeated local")
                used.add(key)
                sub[key] = sort,j
                ts.append(sort)
        return sub,ts

    def signature(self,key):
        if key in self.pending:
            raise Rejected("recursive calls",True)
        if key not in self.calls:
            require(key in self.p["defs"],"unknown function "+key)
            self.pending.add(key)
            _,groups,types,expr = self.p["defs"][key]
            sub,params = self.domains(groups,{},True)
            require(set(types)<=self.labels|self.p["names"].keys() and
                    match_sort(self.visit(expr,sub),len(types))==len(types),"function result type")
            self.calls[key] = params,len(types)
            self.pending.remove(key)
        return self.calls[key]

    def visit(self,x,env,scoring=False,qualified=False):
        op,i,y = x[:3]
        if op=="id":
            if y in env:
                t,idx = env[y]
                # A grouped signature fact reuses a token interval once per
                # owner. Its implicit self must not overwrite another binding.
                ref=f"this/{idx}/{i}" if y=="this" else str(i)
                self.refs[ref] = idx
                return t
            if y=="none": return Empty()
            if y in self.ids: return 1
            if y in ("l","r"): return 1 if "this" in env and not qualified else 2
            if y=="iden": return 2
            if y in ("true","false"): return 0
            raise Rejected("unknown name "+y,y in ("Trace","SeqIdx","valuation","lasso","univ","LearnedLTL"))
        if op=="num": return -1
        if op=="call":
            sig = ([1],HELPERS[y]) if y in HELPERS else self.signature(y)
            require(len(x[3])==len(sig[0]),"argument count")
            for arg,t in zip(x[3],sig[0]):
                match_sort(self.visit(arg,env),t)
            return sig[1]
        if op in OBJECTIVE:
            if not scoring:
                raise Rejected("non-deterministic score environment",True)
            require(arity(self.visit(x[3],env))>0,"set score")
            return 0
        if op=="set" or op.startswith("q"):
            sub,types = self.domains(y,env)
            require(self.visit(x[3],sub,scoring and op=="qall")==0,"binder body")
            return len(types) if op=="set" else 0
        a = self.visit(y,env,scoring and op=="and")
        if op=="not":
            require(a==0,"negation")
            return 0
        if op=="#" or op in QUANT:
            require(arity(a)>0,"multiplicity")
            return -1 if op=="#" else 0
        if op in ("^","*","~"):
            return match_sort(a,2)
        b = self.visit(x[3],env,scoring and op in ("and","implies","if"),op==".")
        if op=="if":
            require(a==0,"guard sort")
            return match_sort(b,self.visit(x[4],env,scoring))
        if op in ("and","or","implies","iff"):
            require(a==b==0,"Boolean arguments")
            return 0
        if op in ("<",">","<=",">="):
            require(a==b==-1,"numeric comparison")
            return 0
        if op in ("<:",":>"):
            domain,rel = (a,b) if op=="<:" else (b,a)
            match_sort(domain,1)
            if isinstance(rel,Empty): return Empty(2)
            require(rel>=2,"restriction")
            return rel
        if op in (".","->"):
            a,b=arity(a),arity(b)
            result=a+b-(2 if op=="." else 0)
            require(min(a,b,result)>0,"relational arguments")
            return result
        t=match_sort(a,b)
        require(arity(t)>0 or op in ("=","!="),"type mismatch")
        return t if op in ("+","-","&") else 0


def envelope_object(envelope):
    def integer(word):
        return -number(word[1:]) if word.startswith("-") else number(word)
    try:
        obj = json.loads(envelope.decode(),object_pairs_hook=distinct,parse_int=integer,
                         parse_constant=lambda v:require(False,v))
        json.dumps(obj,ensure_ascii=False).encode()
        if isinstance(obj,dict) and set(obj)-{"schema","B","trace","optional","objectives"}:
            raise Rejected("unknown JSON field or historical selector. Use checkout 07f98be for older requests")
        require(type(obj) is dict
                and type(obj["schema"]) is int and obj["schema"]==1 and type(obj["trace"]) is str
                and "\x00" not in obj["trace"] and type(obj["B"]) is int and obj["B"]>0,"schema")
        require("objectives" not in obj or type(obj["objectives"]) is list and obj["objectives"],
                "objective array")
        return obj
    except (KeyError,UnicodeError,TypeError,json.JSONDecodeError) as err:
        raise Rejected(str(err)) from err


def compile_bytes(envelope,data):
    try:
        obj = envelope_object(envelope)
        p = split(data)
        require(p["B"]==obj["B"],"B does not match the original operator budget")
        p.update(Parser(p["tokens"]).parse(),requestHash=sha256(envelope).hexdigest(),
                 optional=obj.get("optional",{}),objectives=obj.get("objectives",[]))
        types,bases = identities(p)
        typed = types | p["optional"]
        require(all(x in p["ops"] for x in typed.values()),"identity type")
        for g in p["objectives"]:
            require(type(g) is dict,"objective")
            kind = g["kind"]
            if kind=="min-size":
                require(len(g)==1,"size")
            elif kind in ("max-count","min-count"):
                require(len(g)==2 and g["op"] in p["ops"],"count")
            else:
                ports = {}
                require(kind in ("retain-pairs","retain-ports") and len(g)==2 and type(g["items"]) is list,kind)
                for pair in g["items"]:
                    require(type(pair) is list and len(pair)==2+(kind=="retain-ports") and
                            all(type(x) is str for x in pair),"item")
                    u,v = pair[0],pair[-1]
                    require(u in typed and (v in typed or v in {f"x{i}" for i in range(p["n"])}),"endpoint")
                    if len(pair)==3:
                        r = pair[1]
                        addr=(bases.get(u,u),r)
                        dest=bases.get(v,v)
                        require(r in (("C",) if typed[u] in UNARY else ("L","R")) and
                                ports.setdefault(addr,dest)==dest,"role")
        p["bindings"] = Types(p).refs
        return p
    except (KeyError,UnicodeError,IndexError,TypeError,json.JSONDecodeError) as err:
        raise Rejected(str(err)) from err


def load(request):
    path = Path(request).absolute()
    if path.suffix==".trace":
        data = path.read_bytes()
        raw = json.dumps(dict(schema=1,trace=path.name,B=split(data)["B"])).encode()
    else:
        raw = path.read_bytes()
        doc = envelope_object(raw)
        data = (path.parent/doc["trace"]).read_bytes()
    return raw,data,compile_bytes(raw,data)
