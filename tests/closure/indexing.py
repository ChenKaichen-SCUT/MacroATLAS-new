"""Regenerate branch and proof indexes. Run only on reviewed sources."""
from pathlib import Path
import ast,hashlib,re,csv,sys
from collections import defaultdict

# Explicit function families. No default production rule.
FAMILIES=[
("__init__","T12","*","package","documentation only","index"),
("frontend","T01","*","bytes, declarations, lexical environment","transport, syntax, arity and binding","alpha, owner, ignored fields, signed #"),
("domain","T01","allocate","typed signatures","original caps and alias multiplicities","raised, alias, sibling"),
("domain","T03","bound","hard AST","proof entry","N01-10"),
("domain","T07","normalize pulse classify","samples and graph","period and local successor","U vectors, A01/A02"),
("domain","T08 T10","verify","full recovered graph","source replay and counting","unreachable, ties"),
("inference","T02","pure tag make ground normalize factors","typed local tree and lexical substitution","orient pure equalities and AC, retain occurrence provenance","N01-10, nested, shadow"),
("inference","T03","refine count_bounds World Analysis","sequents, domains, resource counters","R01-10 guards, intervals, clique, cutoffs","structural, 38 variants"),
("active_bounds","T04 T06","*","scope, ranks, signed terms, closed k","safe region ceilings and serialization","D01-08"),
("rectangles","T04 T05","*","arity and physical size","memory guard and ordered expansion","capacity, D02"),
("encoding","T08","skeleton bind slots construct recover","roles, labels, signatures","ordered projection and recovery","V01-02, A06"),
("encoding","T07","operation temporal","label and ordered child vectors","lasso semantics","U exhaustion"),
("relations","T01 T08","rel combine union product_join closure inverse operands atoms Program","typed supports, lexical guard, rank","tuple algebra and occurrence scoring","cells, D06, A04/A05"),
("relations","T05 T06","Program.query_literals","query, threshold cache by rank and number","multiset thresholds","locks"),
("gates","T08 T09","*","signed literal lists, gate keys, limits","total definitions, counters, exact bytes","cells, segment attacks"),
("gates","T09","Fixed freeze Definitions verify_segment","sealed bytes","independent signed row recognition","segment attacks"),
("gates","T10","Circuit.evaluate","ordered projection","one topological pass","projection faults"),
("search","T11","data digest save append require Monitor Run solve","command, clocks, stage, counters","integrity, deadline, failure closure","clock and frame mutations"),
("search","T05 T06 T12","Run.execute Run.lex Run.decide Run.inherit","closed previous proof, gain and rank","one expansion, gap-free k and exact predicates","D01-08, locks"),
("search","T09 T11","Run.exchange Run.begin_prefix","payload, session, receipt","load and cursor accounting","byte and sequence attacks"),
("search","T10","Run.check_sat","current projection and graph","assumptions and source verification","projection and graph attacks"),
("backends","T09 T11","*","frame, process and deadline","single worker lifetime, isolation","protocol faults"),
("solve_extensions","T01 T11","*","public CLI flags","single dispatch and exit code","index, bad option"),
("source","T01 T07 T08","*","external bytes, graph","independent interpretation","universe"),
("model","T08 T09 T10","*","external signatures and gates","ordered clauses and projection","V01, swap"),
("certificate","T05 T06 T11 T12","*","journal and original request","inductive replay","resealed attacks"),
("active","T04 T05 T06","*","prior proof and region","independent bounds and predicates","D01-08"),
("verify_source_certificate","T11","*","external budget","invocation binding","wrong request")]
def index(out):
    out.mkdir(exist_ok=True)
    root=Path("method/release")
    files=sorted(root.glob("*.py"))+[Path("scripts/solve_extensions.py")]
    external=[Path("scripts/audit5")/(x+".py") for x in ("active","certificate","model","source","inference")]
    external.append(Path("scripts/verify_source_certificate.py"))
    with (out/"specialization-audit.tsv").open("w") as spec,(out/"reverse.tsv").open("w") as rev:
        s,r=[csv.writer(f,delimiter="\t",lineterminator="\n") for f in (spec,rev)]
        s.writerow(("file","function","line","condition / constant / lookup","source","purpose","proof","distinguishing check"))
        r.writerow(("file","sha256","function","lines","proof","calls"))
        for f in files+external:
            data=f.read_bytes()
            h=hashlib.sha256(data).hexdigest()
            tree=ast.parse(data)
            if f in files:
                docs={ast.get_docstring(z,clean=False) for z in ast.walk(tree) if isinstance(z,(ast.Module,ast.ClassDef,ast.FunctionDef))}
                for node in ast.walk(tree):
                    if isinstance(node,(ast.Import,ast.ImportFrom)):
                        deps=[node.module] if isinstance(node,ast.ImportFrom) and node.module else [k.name for k in node.names]
                        assert all(d.split(".")[0] in sys.stdlib_module_names|{x.stem for x in files}|{"release"} for d in deps),deps
                    if isinstance(node,ast.Constant) and isinstance(node.value,str) and node.value not in docs:
                        assert not re.search(r"(?:^x[0-9]+$|Robot|PL2|D0[1-8]|N0[1-9]|A0[1-7]|V0[12]|expectations[.]json)",node.value),node
                assert all(x not in data for x in (b"getenv",b"environ[",b"__import__",b"exec(",b"datasets/",b"urlopen",b"socket."))
            def visit(node,name=""):
                if isinstance(node,(ast.ClassDef,ast.FunctionDef)):name=(name+"."+node.name).lstrip(".")
                if f==external[-2]:info=("T02 T03","external typed sequents","independent normal form and proof replay","proof attacks")
                else:
                    info=None
                    for module,T,keys,src,why,test in FAMILIES:
                        if f.stem!=module:continue
                        if not name or keys=="*" or any(name==key or name.startswith(key+".") for key in keys.split()):
                            info=(T,src,why,test)
                if isinstance(node,ast.FunctionDef):
                    assert info,(f,name)
                    calls=sorted(set(ast.unparse(n.func) for n in ast.walk(node) if isinstance(n,ast.Call)))
                    r.writerow((f,h,name,f"{node.lineno}-{node.end_lineno}",info[0]," ".join(calls)))
                if f in files:
                    cond=None
                    if isinstance(node,(ast.If,ast.While,ast.IfExp,ast.Assert)):cond=node.test
                    elif isinstance(node,(ast.Compare,ast.BoolOp,ast.Subscript,ast.ExceptHandler,ast.For)):cond=node.iter if isinstance(node,ast.For) else node
                    elif isinstance(node,ast.Constant) and (type(node.value) is int or isinstance(node.value,str) and len(node.value)<120):cond=node
                    elif isinstance(node,ast.Call) and ast.unparse(node.func).split(".")[-1] in ("sort","sorted","get","setdefault","require","check","open","read_bytes","read_text","Popen"):cond=node
                    if cond is not None:
                        assert info,(f,name)
                        T,src,why,test=info
                        s.writerow((f,name or "module",node.lineno,ast.unparse(cond).replace("\n"," "),src,why,T,test))
                for child in ast.iter_child_nodes(node):visit(child,name)
            visit(tree)
        for f in [Path("scripts/ReleaseSolver.java"),*sorted(Path("method/src/main").rglob("*.kt"))]:
            java=f.suffix==".java"
            T="T09 T11" if java else "T01 T12"
            h=hashlib.sha256(f.read_bytes()).hexdigest()
            name="module"
            for i,line in enumerate(f.read_text().splitlines(),1):
                match=re.search(r"(?:fun|void|VecInt|String|int)\s+(\w+)\(",line)
                if match:
                    name=match[1]
                    r.writerow((f,h,name,i,T,line.strip()))
                if line.strip():
                    s.writerow((f,name,i,line.strip(),"wire" if java else "CLI path","SAT4J framing and temporary assumptions" if java else "direct forwarding",T,"isolation" if java else "index"))
if __name__=="__main__":index(Path(sys.argv[1]))
