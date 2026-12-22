"""Materialize the frozen reverse index. Run at the root of the source archive."""
from pathlib import Path
import ast,csv,hashlib,re,sys
from importlib.util import resolve_name


def index(old,out):
    root=Path("method/release")
    script=Path("scripts")
    proof=Path("spec/single/mapping.tsv")
    rules=list(csv.DictReader(proof.read_text().splitlines(),delimiter="\t"))
    assert [int(row["rule"]) for row in rules]==list(range(1,27))
    before,after=[],[]
    def paths(where):
        return sorted([*(where/root).glob("*.py"),*(where/"method/src/main").rglob("*.kt"),
                       where/script/"solve_extensions.py",where/script/"ReleaseSolver.java"])
    modules={
        "inference":"03 05 06 07 11 20 21 26","frontend":"01 02 03","domain":"03 05 06 12 13","active_bounds":"06 07 20","rectangles":"16 21",
        "encoding":"04 08 13 22","relations":"05 09 10 14 15 17","gates":"08 11 17 22",
        "search":"16 18 19 21 22 23 24 25 26","backends":"23 25","solve_extensions":"24",
        "source":"01 02 03 04 05 09 10 11 13 14 15 17","model":"03 04 08 12 22",
        "certificate":"01 17 18 19 21 22 23 24 25 26","active":"06 07 16 17 20 21",
        "verify_source_certificate":"24 25 26"}
    bindings={
        "Run.execute":"03 16 19 20 21 26","Run.decide":"17 22 23 25","Run.lex":"17 18",
        "Run.inherit":"19 25","Run.check_sat":"04 05 22","solve":"24 25 26","Run.time_check":"25",
        "Program.query_literals":"17","Program.eval":"09 10 11 14","Program.register":"14","Program.credit":"14",
        "Program.measures":"05 14 15","Program.__init__":"05 09 14 15","Program.bindings":"10",
        "allocate":"03","bound":"06","normalize":"12","pulse":"13","classify":"13","slots":"08",
        "bind":"04","temporal":"13","recover":"08 22","outside":"20","start":"21","layout":"16",
        "Circuit.cnf":"22","Circuit.at_least":"17","Circuit.compare":"11","Circuit.count4":"11",
        "Circuit.unique":"04 08","frame":"23","validate_return":"23","validate_model":"04 08 22"}
    def counts(base):
        files=paths(base)
        func=ast.parse((base/script/"solve_extensions.py").read_text())
        flags=[z.args[0].value for z in ast.walk(func) if isinstance(z,ast.Call)
               and getattr(z.func,"attr",None)=="add_argument" and z.args]
        opts=sorted(set(flags)-{"--request","--output","--timeout-ms"})
        print(len(files),"files",sum(len(f.read_bytes().splitlines()) for f in files),"lines",len(opts),"selectors",opts)
        return opts
    assert counts(old)==counts(Path())==[]
    frozen=paths(Path())
    audit=[script/"verify_source_certificate.py",*(script/"audit5"/(m+".py") for m in ("active","source","model","inference","certificate"))]
    imports={}
    with (out/"reverse.tsv").open("w") as f:
        print("file\tsha256\tline\tfunction\tforward rules\tcalls / branch lines",file=f)
        for path in frozen+audit:
            raw=path.read_bytes()
            ident=hashlib.sha256(raw).hexdigest()
            def emit(name,line,hint,where):
                print(path,ident,line,name,hint,where,sep="\t",file=f)
            if path.suffix!=".py":
                for n,z in enumerate(raw.decode().splitlines(),1):
                    match=re.search(r"(?:fun|void|VecInt|String|int)\s+(\w+)\(",z)
                    if match:emit(match[1],n,"23" if path.suffix==".java" else "24",z.strip())
                continue
            tree=ast.parse(raw)
            if path in frozen:
                assert all(b not in raw for b in [b"MACROATLAS_",b"importlib",b"__import__",b"getenv",
                    b"os.environ",b"baselines",b"audit5",b"blocks.",b'["engine"]',b"findAny"])
                mods=set()
                for node in ast.walk(tree):
                    if isinstance(node,ast.Import):mods.update(z.name for z in node.names)
                    if isinstance(node,ast.ImportFrom):
                        if node.module:mods.add(node.module)
                        else:mods.update(z.name for z in node.names)
                imports[path.stem]=sorted(mods)
            def visit(node,prefix=""):
                for fn in ast.iter_child_nodes(node):
                    if isinstance(fn,(ast.FunctionDef,ast.ClassDef)):
                        name=prefix+fn.name
                        if isinstance(fn,ast.FunctionDef):
                            calls=sorted({ast.unparse(x.func) for x in ast.walk(fn) if isinstance(x,ast.Call)})
                            branches=sorted({x.lineno for x in ast.walk(fn) if isinstance(x,(ast.If,ast.IfExp,ast.While,ast.ExceptHandler))})
                            emit(name,fn.lineno,bindings.get(name,modules[path.stem])," ".join(calls)+" / "+str(branches))
                        visit(fn,name+".")
                    else:visit(fn,prefix)
            visit(tree)
    for k,children in sorted(imports.items()):print(k,"->",", ".join(children))
    assert sorted(z.name for z in Path("target/classes").rglob("*.class"))==sorted([
        "CLIKt.class","ExperimentMain.class","ExtensionMain.class","ReleaseEntry.class",
        "ReleaseEntry$dispatch$script$1.class","ReleaseEntry$dispatch$script$2.class",
        "ReleaseSolver.class"])
    worker=(script/"ReleaseSolver.java").read_text()
    assert not any(k in worker for k in ("CompUtil","TranslateAlloy","kodkod","ed"+"u.mit."))
    assert worker.count("SolverFactory.newDefault()")==worker.count("solver.isSatisfiable(")==1
    assert not any(b".alloy(" in p.read_bytes() for p in frozen)
    for path in frozen:
        if path.suffix==".kt":
            assert "getenv" not in path.read_text()
            assert any(x in path.read_text() for x in ("ReleaseEntry.dispatch","scripts/solve_extensions.py"))
    # Keep the historical inventory. Use a separate explicit map for closure changes.
    import runpy
    runpy.run_path("tests/closure/indexing.py")["index"](out/"closure")
    print("production graph, archive-only alternatives and launcher class inventory checked")


if __name__=="__main__":index(*map(Path,sys.argv[1:]))
