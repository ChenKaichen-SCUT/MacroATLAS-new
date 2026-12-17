"""Generate and check the R6 review index. No import of any solver."""
import ast
import csv
from hashlib import sha256
import io
from pathlib import Path
import re
import sys
from zipfile import ZipFile

root=Path(__file__).resolve().parents[2]
dest=root/"spec/round6"
def rows(data,sep="\t"):
    return list(csv.DictReader(io.StringIO(data),delimiter=sep))
def read(f):
    return (root/f).read_text(encoding="utf8")
def save(name,items):
    buf=io.StringIO()
    w=csv.DictWriter(buf,fieldnames=items[0].keys(),delimiter="\t",lineterminator="\n")
    w.writeheader()
    w.writerows(items)
    data=buf.getvalue().encode()
    if sys.argv[1:]==["--write"]:
        (dest/name).write_bytes(data)
    elif (dest/name).read_bytes()!=data:
        raise ValueError("stale "+name)


# Each entry maps named semantic components to rules. Nested helpers inherit
# the enclosing transformation unless explicitly refined. No default file rule.
mappings="""
frontend Rejected.__init__ require distinct load = BYTES SOURCE DIRECT
frontend number = NUM BUDGET
frontend split = TRACE BUDGET LEX BYTES CLOCK
frontend Parser.__init__ Parser.t Parser.match Parser.pop Parser.name = LEX GROUP
frontend Parser.head Parser.begins Parser.bind = GROUP BIND QNT
frontend Parser.rank = RANK NUM
frontend Parser.expr Parser.block Parser.parse = GROUP LEX PROFILE SOFT QNT FUNCTION
frontend identities = NAMES ALIASES SCOPE
frontend Empty.__init__ arity match_sort = TYPES NONE
frontend Types.__init__ Types.domains Types.signature Types.visit = BIND TYPES FUNCTION NONE CALL ACTIVE
frontend compile_bytes = BYTES BUDGET SOURCE TYPES ALIASES HIT PORTS
domain scopes = SEQUENCE POLICY
domain allocate = SCOPE NAMES OBJECT
domain bound = BOUNDS ROOT CONFLICT INFER
domain normalize = CLOCK CACHE
domain pulse classify = CLOCK UNTIL WITNESS
domain verify = OBJECT NAMES REACH POINT PORTS COST WITNESS
domain render = EXPAND LEVELS
domain tiny = EXPLICIT SEQUENCE QUERY LEVELS UNCERTAIN LIMITS
relations rel combine union inverse = REL PORTS
relations product_join = JOIN REACH
relations closure = PATH REACH
relations operands = SOFT PROFILE ROOT
relations atoms = OBJECT PORTS POINT
relations Program.__init__ = ALIASES HIT COST REACH POINT HARD RANK SOFT
relations Program.register Program.credit = RANK ACTIVE SOFT HARD
relations Program.bindings = BIND QNT ACTIVE
relations Program.eval = BOOL REL JOIN PATH SET QNT NUM ACTIVE HARD CALL NONE PROFILE POINT
relations Program.restrict = JOIN
relations Program.quantify = QNT
relations Program.measures = RANK COST POINT EXTREME
relations Program.request = QUERY LOCK DELTA
gates Circuit.__init__ Circuit.variable Circuit.gate Circuit.add Circuit.descriptor = MODEL POINT
gates Circuit.poll = LIMITS UNCERTAIN
gates Circuit.all Circuit.any Circuit.same Circuit.select = BOOL POINT
gates Circuit.unique = OBJECT NAMES PORTS
gates Circuit.at_least Circuit.count4 Circuit.compare = NUM LOCK RANK
gates Circuit.evaluate = MODEL WITNESS
gates Circuit.reachable Circuit.alloy Circuit.smt = MODEL
blocks reachable_types profile_action = PROFILE8 SAMPLE
blocks analyze = DEMAND POSITIONS EQUALITY MOORE CACHE WIDTH
blocks normal = GLOBAL
blocks action = SAMPLE
blocks catalog = WORDS GLOBAL MULTI SAMPLE SINGLETON PROFILE8 CACHE
blocks tile = SLOTS CONTRACT DISTANCE WIDTH SINGLETON
blocks protect = CONTRACT PRIVATE SINGLETON PORTS
blocks regions = CONTRACT PRIVATE CONTEXTS EXPAND WIDTH
encoding skeleton = OBJECT SLOTS
encoding bind = SCOPE NAMES ALIASES PORTS
encoding operation temporal = UNTIL CLOCK SYMBOLIC CONTEXTS QUERY
encoding action_kind closed_time = SYMBOLIC PROFILE8 CACHE
encoding construct = POINT QUERY SLOTS MODEL EXPLICIT SYMBOLIC
encoding recover = EXPAND WITNESS NAMES
backends MissingDecision.__init__ = UNCERTAIN
backends Alloy.__init__ Alloy.close Alloy.execute = MODEL EVENT UNCERTAIN LIMITS
backends SMT.__init__ SMT.close SMT.execute = MODEL EVENT UNCERTAIN LIMITS CACHE
search layout capacity = LIMITS UNCERTAIN SLOTS WIDTH
search metrics = WIDTH MODEL EVENT
search dump append digest = EVENT SCHEMA
search config validate = INVOKE ENTRY POLICY WIDTH LEVELS
search optimism = RESIDUAL EXTREME
search Run.__init__ Run.time_check = UNCERTAIN LIMITS CACHE
search Run.event = EVENT SCHEMA
search Run.decide = QUERY CACHE LOCK MODEL EVENT WITNESS EXPAND LIMITS
search Run.lex = LOCK DELTA EXTREME
search Run.fixed_scope = POLICY RESIDUAL EXTREME BOUNDS CONFLICT CACHE SEQUENCE UNCERTAIN WIDTH
search Run.execute = SEQUENCE LEVELS TOTAL CERT
search solve = ENTRY DIRECT SCHEMA UNCERTAIN TOTAL SOURCE
release_smt adjacency = OBJECT PORTS EXPLICIT
release_smt equations = UNTIL CLOCK EXPLICIT
released explicit = EXPLICIT OBJECT PORTS
solve_extensions main @ = ENTRY INVOKE DIRECT
solve_extensions aggregate recover = ENTRY UNCERTAIN
extensions @ = ENTRY INVOKE
verify_source_certificate @ main read unique need verify = ENTRY INVOKE DIRECT SCHEMA CERT
source check unique sha inputs = BYTES SOURCE BUDGET TRACE
source decimal = BUDGET NUM
source scan = LEX SOURCE
source Grammar.__init__ Grammar.at Grammar.take Grammar.eat Grammar.name Grammar.names = LEX BIND
source Grammar.rank = RANK
source Grammar.binding Grammar.groups = GROUP BIND QNT
source Grammar.block Grammar.expr Grammar.equiv Grammar.implies Grammar.neg Grammar.binary Grammar.multiplicity Grammar.union Grammar.count Grammar.arrow Grammar.ranges Grammar.join Grammar.atom Grammar.module = GROUP FUNCTION LEX TYPES PROFILE
source declaration_types = NAMES SCOPE ALIASES
source validate = BIND TYPES FUNCTION QNT CALL NONE HIT PORTS ALIASES ACTIVE
source read_bytes read = SOURCE BYTES DIRECT
source scope = SCOPE
source close = PATH REACH
source within = NUM
source conjuncts = SOFT PROFILE
source interpret = POINT ALIASES HIT COST HARD SOFT RANK OBJECT PORTS ACTIVE REACH
source interpret.evaluate = BOOL REL PATH JOIN SET QNT NUM CALL NONE HARD ACTIVE PROFILE
source interpret.choices = QNT BIND SET
source samples = CLOCK UNTIL CONTEXTS
source verify_graph = WITNESS EXPAND NAMES SCOPE POINT
source enumerate_graphs = EXPLICIT OBJECT NAMES
source gains truth optimum = RANK EXPLICIT TOTAL POLICY EXTREME QUERY
model read canonical same = SCHEMA MODEL
model normalize = CLOCK CACHE
model allocation = SCOPE ROOT INFER CONFLICT BOUNDS
model action = SAMPLE
model reduced = GLOBAL
model reference_types reference_action = SAMPLE PROFILE8 SYMBOLIC
model directory = WIDTH CACHE POSITIONS WORDS GLOBAL MULTI SAMPLE MOORE DEMAND EQUALITY SINGLETON DISTANCE
model render = MODEL BOOL NUM
model check_layout = LIMITS WIDTH SLOTS MODEL
model segmentation = PRIVATE CONTRACT SINGLETON CONTEXTS EXPAND PORTS
model validate_model = WITNESS MODEL QUERY POINT SYMBOLIC
certificate all_graphs = EXPLICIT CERT SEQUENCE
certificate lines fields natural inventory = EVENT SCHEMA
certificate sequence = SEQUENCE POLICY
certificate matches = QUERY DELTA LOCK
certificate formula = EXPAND LEVELS
certificate direct_bytes = DIRECT TRACE BUDGET
certificate invocation = ENTRY INVOKE POLICY DIRECT SCHEMA
certificate incomplete = UNCERTAIN LIMITS EVENT
certificate verify = EVENT MODEL CERT TOTAL POLICY RESIDUAL EXTREME ENTRY SOURCE DIRECT WITNESS LEVELS SCHEMA LOCK DELTA CACHE
certificate verify.consume = WITNESS LOCK DELTA EVENT MODEL CERT QUERY CACHE
"""
mapping={}
for line in mappings.strip().splitlines():
    key,ids=line.split(" = ")
    unit,*names=key.split()
    for name in names:
        assert (unit,name) not in mapping
        mapping[unit,name]=ids
rules=rows(read(dest/"contracts.psv"),"|")
with ZipFile(Path(__file__).with_name("MacroATLAS-R6-kit.zip")) as kit:
    old_notes=rows(kit.read("review-65.tsv").decode("utf-8-sig"))
old=rows(read("spec/round5/obligations.tsv"))
previous=rows(read("spec/round5/implementation.tsv"))
ids=[r["rule"] for r in rules]
assert [r["规则"] for r in old_notes]==[r["rule"] for r in old]==[r["rule"] for r in previous]==ids[:65]
assert len(set(ids))==len(ids)==77
assert not set(" ".join(mapping.values()).split())-set(ids)
entries={}
calls=[]
occupied=set()
def register(p,name,start,end,sites,role,proofs):
    key=p.stem+"."+name
    assert key not in entries,key
    entries[key]=dict(id=key,path=p.as_posix(),lines=f"{start}-{end}",role=role,
                      rules=proofs,callers=set(),controlAndValueSites=sites,sha256=sha256(read(p).encode()).hexdigest())

class Sites(ast.NodeVisitor):
    def __init__(self,caller):
        self.items={}
        self.caller=caller
    def add(self,k,v):
        self.items.setdefault(k,set()).add(v.lineno)
    def visit_Call(self,node):
        fn=node.func
        val=fn.id if isinstance(fn,ast.Name) else fn.attr if isinstance(fn,ast.Attribute) else "<indirect>"
        self.add("call",node)
        calls.append((self.caller,val,node.lineno,ast.unparse(fn)))
        if val in {"set","dict","min","max","sorted","sort","setdefault","get","int","list","tuple","range",
                   "Counter","round","floor","lru_cache","enumerate","zip","sum","abs","len","next","all","any"}:
            self.add(val,node)
        # Grammar.binary receives a bound method to invoke per operand.
        if isinstance(fn,ast.Attribute) and fn.attr=="binary" and node.args:
            child=node.args[0]
            calls.append((self.caller,child.attr,node.lineno,ast.unparse(child)))
        self.generic_visit(node)
    def visit_Attribute(self,n):
        if n.attr=="time_check" and self.caller=="search.Run.decide":
            calls.append((self.caller,"time_check",n.lineno,ast.unparse(n)))
        if n.attr in {"t","cached","memo","worker","solver","deadline","pending"}:
            self.add(n.attr,n)
            if n.attr=="t": calls.append((self.caller,"t",n.lineno,"property"))
        self.generic_visit(n)
    def visit_FunctionDef(self,n): pass
    def visit_ClassDef(self,n): pass
    def generic_visit(self,n):
        if isinstance(n,(ast.Set,ast.Dict,ast.If,ast.IfExp,ast.Compare,ast.BoolOp,ast.Return,ast.Raise,
                         ast.While,ast.For,ast.Continue,ast.Break,ast.ExceptHandler,ast.Try,ast.With,
                         ast.DictComp,ast.SetComp,ast.ListComp,ast.GeneratorExp,ast.BinOp,ast.Assert)):
            self.add(type(n).__name__,n)
        super().generic_visit(n)
    def show(self):
        return " ".join(k+"="+",".join(map(str,sorted(v))) for k,v in sorted(self.items.items()))

def examine(p,role):
    tree=ast.parse(read(p))
    def scan(t,prefix=""):
        for n in t.body:
            if isinstance(n,ast.ClassDef):
                scan(n,prefix+n.name+".")
            if not isinstance(n,ast.FunctionDef): continue
            name=prefix+n.name
            if p.stem in ("extensions","verify_source_certificate") and (p.stem,name) not in mapping: continue
            follow(n,name)
            scan(n,name+".")
            # Functions inside loops (notably the lock consumer) are indexed below.
    def follow(n,name):
        key=(p.stem,name)
        if p.stem+"."+name in entries: return
        while key not in mapping:
            assert "." in key[1],key
            key=key[0],key[1].rsplit(".",1)[0]
        occupied.add(key)
        v=Sites(p.stem+"."+name)
        if isinstance(n,ast.FunctionDef):
            for d in n.args.defaults+n.decorator_list:
                v.add("defaultOrDecorator",d)
                v.visit(d)
        for line in n.body: v.visit(line)
        register(p,name,getattr(n,"lineno",1),getattr(n,"end_lineno",len(read(p).splitlines())),v.show(),role,mapping[key])
        def inner(node):
            for sub in ast.iter_child_nodes(node):
                if isinstance(sub,ast.FunctionDef):
                    if name!="@": follow(sub,name+"."+sub.name)
                elif not isinstance(sub,ast.ClassDef):
                    inner(sub)
        inner(n)
    scan(tree)
    if (p.stem,"@") in mapping: follow(tree,"@")
    if p.stem not in ("extensions","verify_source_certificate"):
        assert sum(isinstance(n,ast.FunctionDef) for n in ast.walk(tree))==sum(x.startswith(p.stem+".") and not x.endswith(".@") for x in entries),p

for p in sorted((root/"method/release").glob("*.py")):
    examine(p.relative_to(root),"producer")
for f in ("baselines/atlas_b/released.py","baselines/oracle/release_smt.py",
          "baselines/oracle/extensions.py","scripts/solve_extensions.py"):
    examine(Path(f),"producer")
for f in ("audit5/source.py","audit5/model.py","audit5/certificate.py","verify_source_certificate.py"):
    examine(Path("scripts")/f,"checker")
assert occupied==set(mapping),set(mapping)-occupied

# Resolve lexical names and imports. Known receiver types are from the
# production constructors. Both transport alternatives are counted.
imports={}
for unit in sorted({k[0] for k in mapping}):
    f=next(v["path"] for k,v in entries.items() if k.startswith(unit+"."))
    imports[unit]={}
    for item in ast.walk(ast.parse(read(f))):
        if isinstance(item,ast.ImportFrom) and item.module:
            for n in item.names:
                imports[unit][n.asname or n.name]=item.module.split(".")[-1]+"."+n.name

def targets(caller,token,syntax):
    unit=caller.split(".")[0]
    if syntax=="property":
        if caller.startswith("frontend.Parser."): yield "frontend.Parser.t"
        return
    if syntax==token:
        path=caller
        while path:
            candidate=path+"."+token
            if candidate in entries or candidate+".__init__" in entries:
                yield candidate
                return
            path=path.rpartition(".")[0]
        if token in imports[unit]: yield imports[unit][token]
        return
    receiver=syntax.rsplit(".",1)[0]
    if receiver=="self":
        yield ".".join(caller.split(".")[:2])+"."+token
    elif receiver in ("c","self.c","m.c"):
        yield "gates.Circuit."+token
    elif receiver in ("m","pr","program"):
        yield "relations.Program."+token
    elif receiver=="run":
        yield "search.Run."+token
    elif receiver=="frontend":
        yield "frontend."+token
    elif receiver in ("worker","self.backend"):
        for transport in ("Alloy","SMT"):
            yield "backends."+transport+"."+token
    elif receiver.startswith("Grammar("): yield "source.Grammar."+token
    elif receiver.startswith("Parser("): yield "frontend.Parser."+token

for caller,token,line,syntax in calls:
    for target in targets(caller,token,syntax):
        if target+".__init__" in entries: target+=".__init__"
        if target in entries: entries[target]["callers"].add(f"{caller}@{line}")

src=Path("method/src/main/kotlin/cmu/s3d/ltl")
for f in ("app/CLI.kt","experiment/ExperimentMain.kt","extensions/ExtensionMain.kt","extensions/ReleaseEntry.kt"):
    p=src/f
    lines=read(p).splitlines()
    full=p.stem=="ReleaseEntry"
    start=next(i for i,line in enumerate(lines,1) if ("fun dispatch(" if full else "ReleaseEntry.dispatch(") in line)
    stop=len(lines) if full else start
    register(p,"dispatch" if full else "main",start,stop,"routing="+",".join(map(str,range(start,stop+1))),
             "producer","ENTRY INVOKE")
    if not full: entries[p.stem+".main"]["callers"].add("JVM")
entries["ReleaseEntry.dispatch"]["callers"].update(["CLI.main","ExperimentMain.main","ExtensionMain.main"])
entries["solve_extensions.main"]["callers"].update(["ReleaseEntry.dispatch","extensions.@","CLI"])
java=Path("scripts/ReleaseSolver.java")
lines=read(java).splitlines()
cuts=[next(i for i,line in enumerate(lines,1) if x in line) for x in ("class Timing","void execute","void main")]+[len(lines)+1]
for i,name in enumerate(("Timing.solve","execute","main")):
    area=range(cuts[i],cuts[i+1])
    register(java,name,cuts[i],cuts[i+1]-1,"control="+",".join(str(j) for j in area
              if re.search(r"if |while |for |throw |catch |break|continue|\?|solver|opt\.",lines[j-1])),
              "producer","MODEL EVENT UNCERTAIN")
    entries["ReleaseSolver."+name]["callers"].add(("Alloy callback","ReleaseSolver.main","backends.Alloy.execute")[i])
for key,origins in {
    "encoding.operation":["encoding.temporal"],"gates.Circuit.all":["encoding.closed_time","encoding.operation"],
    "gates.Circuit.any":["encoding.closed_time","encoding.operation"],
    "search.solve":["API"],"search.config":["API"],"certificate.verify":["API","verify_source_certificate.verify"],
    "verify_source_certificate.main":["CLI"],"frontend.load":["API"],"source.read":["API"],
    "search.Run.time_check":["gates.Circuit.poll"],"domain.tiny.check_deadline":["gates.Circuit.poll"],
    "gates.Circuit.evaluate.bit":["relations.Program.measures"],"backends.Alloy.execute":["search.Run.decide"],
    "backends.SMT.execute":["search.Run.decide"],"source.interpret.evaluate.go":["source.interpret.evaluate"],
    "domain.render.visit":["domain.render.visit"],"certificate.formula.show":["certificate.formula.show"],
    "source.samples.table":["source.samples.table"],"source.samples.table.until":["source.samples.table"],
    "model.render.resolve":["model.render"],"gates.Circuit.alloy.lit":["gates.Circuit.alloy"],
    "gates.Circuit.smt.atom":["gates.Circuit.smt"],"model.validate_model.bit":["model.validate_model"],
    "model.directory.labels":["model.directory"],"model.reference_action.evaluate":["model.reference_action"],
    "frontend.distinct":["frontend.compile_bytes","frontend.load","search.solve"],
    "source.unique":["certificate.lines","certificate.verify","model.read","source.inputs"],
    "verify_source_certificate.unique":["verify_source_certificate.read"]
}.items():
    entries[key]["callers"].update(origins)
for key,e in entries.items():
    e["callers"]=" ".join(sorted(e["callers"])) or ("module" if key.endswith(".@") else "library")
save("functions.tsv",list(entries.values()))
more={
    "NONE":("P01","TYPES","relational values","reject incompatible sorts"),
    "ALIASES":("P05","HIT NAMES","each retention level","rebuild concrete sets"),
    "POSITIONS":("P06","DEMAND","both partitions","retain label literally"),
    "PROFILE8":("P08","GLOBAL CLOCK","time key","retain word with X"),
    "SINGLETON":("P09","PRIVATE NAMES","tile and expansion","reserve literal input"),
    "WIDTH":("P09","SLOTS CONTRACT","representation only","narrow or explicit"),
    "SYMBOLIC":("P10","PROFILE8","block entrance","classic orbit"),
    "LIMITS":("P11","UNCERTAIN","termination","no exclusion"),
    "DIRECT":("P13","SOURCE","proof scope","reject mismatch"),
    "LEVELS":("P13","DIRECT EVENT","grade","internal or conditional"),
    "SCHEMA":("P13","EVENT MODEL","closed transcripts","reject incomplete"),
    "INVOKE":("P13","ENTRY","routing","reject conflicts")}
review=[]
for i,r in enumerate(rules):
    k=r["rule"]
    proofs=[key for key,e in entries.items() if k in e["rules"].split()]
    production=[key for key in proofs if entries[key]["role"]=="producer"]
    checker=[key for key in proofs if entries[key]["role"]=="checker"]
    assert production and checker,k
    if k in more:
        theorem,deps,consumer,fallback=more[k]
        prior="R6"
    else:
        theorem,deps,consumer,fallback=[old[i][x] for x in ("proof","dependencies","consumer","uncertain")]
        prior=old_notes[i]["复核范围"]
    kind="exact"
    if k in "ROOT INFER CONFLICT BOUNDS RESIDUAL EXTREME DISTANCE".split(): kind="necessary or bound"
    if k in "DEMAND EQUALITY MOORE PRIVATE MULTI CONTEXTS CONTRACT SINGLETON WIDTH QUERY POLICY DELTA TOTAL".split(): kind="existence and score"
    if k in "MODEL EVENT CERT ENTRY SOURCE WITNESS UNCERTAIN DIRECT LEVELS SCHEMA INVOKE LIMITS".split(): kind="evidence contract"
    if k in "MODEL TOTAL CERT QUERY POINT SYMBOLIC".split(): shared="shared construct and gates for model attribution, independent source truth"
    elif k in "DIRECT ENTRY INVOKE SCHEMA EVENT SOURCE LEVELS".split(): shared="trusted external bytes, options, JSON, filesystem"
    elif k in "UNCERTAIN LIMITS".split(): shared="runtime, clocks, solver exceptions"
    else: shared="shared mathematical contract, separate source semantics"
    grade={"P":"已证明并核过实现","S":"仅源码审阅","F":"有限域验证","T":"依赖可信组件"}[r.pop("grade")]
    review.append(dict(rule=k,proof=theorem,prior=prior,dependencies=deps,kind=kind,
             forall=r["objects"],guardAndMap=r["guard and representation"],claim=r["claim"],
             production=" ".join(production),callers="functions.tsv / callers by id",
             consumer=consumer,otherwise=fallback,checker=" ".join(checker),shared=shared,
             separator=r["distinguishing observation"],status=grade))
save("review.tsv",review)
print(len(review),"rules,",len(entries),"entry and function rows, controls and reverse references indexed")
