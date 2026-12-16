"""Executable cross-index of the reviewed language, implementation and proof contracts."""
import ast
import csv
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
SPEC=ROOT/"spec/round4"
K=ROOT/"method/src/main/kotlin/cmu/s3d/ltl"
P=ROOT/"baselines/oracle"
AB=ROOT/"baselines/atlas_b/src/main/kotlin/cmu/s3d/ltl/experiment"
S=ROOT/"scripts"


def need(x,why):
    if not x:
        raise ValueError(why)


def contents(path):
    return path.read_text(encoding="utf8")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ledger(path):
    with path.open(encoding="utf-8-sig",newline="") as f:
        lines=list(csv.DictReader(f))
    result={z["ruleId"]:z for z in lines}
    need(len(lines)==len(result),"duplicate obligation")
    return result


def index():
    out={}
    for n,paths in [
        ("01",[K/"extensions/ProblemCompiler.kt",K/"samples2ltl/TaskParser.kt",P/"extension_spec.py",P/"rq1_exact_smt.py"]),
        ("02",[K/"extensions/Expanded.kt",K/"extensions/Problem.kt",AB/"MatchedDecisions.kt",P/"extension_verify.py"]),
        ("03",[K/"extensions/Problem.kt",K/"extensions/ProblemCompiler.kt",P/"extension_spec.py"]),
        ("04",[K/"macro/constraint/SubtreeObserver.kt",AB/"MatchedDecisions.kt",P/"extension_encoding.py"]),
        ("05",[K/"extensions/Proof.kt",P/"extension_spec.py"]),
        ("06",[K/"extensions/BinaryBoundAnalyzer.kt",K/"extensions/Problem.kt",K/"extensions/OrderedEnumeration.kt"]),
        ("07",[K/"extensions/LegacyBridge.kt",K/"extensions/ExtensionMain.kt",K/"app/CLI.kt",K/"experiment/ExperimentMain.kt",
               K/"macro/search/RecognizedConstraintAnalyzer.kt",S/"solve_extensions.py"]),
        ("08",sorted((K/"macro/constraint").glob("*.kt"))),
        ("09",sorted((K/"macro/fiber").glob("*.kt"))+sorted((K/"macro/unary").glob("*.kt"))+[K/"macro/search/MacroCompilationContext.kt"]),
        ("10",sorted((K/"macro/kernel").glob("*.kt"))+[K/"macro/search"/(x+".kt") for x in
              ("MacroDecisions","MacroAlloyModelBuilder","FinalSolutionVerifier","MacroLearner")]+
              [K/"extensions/OrderedEnumeration.kt",AB/"MatchedDecisions.kt",P/"extension_encoding.py"]),
        ("11",[K/"extensions/BinaryBoundAnalyzer.kt",K/"extensions/AlloyDecisions.kt"]),
        ("12",[K/"extensions/Search.kt",K/"macro/search/MacroDecisions.kt",P/"extensions.py"]),
        ("13",[S/"source_proof.py",S/"verify_source_certificate.py",S/"round4_attacks.py",S/"round4_audit.py"]),
        ("14",[S/"round4_study.py",S/"round3_graphs.py",S/"round2_audit.py",S/"round3_audit.py",
               S/"validate_round3.py",S/"validate_round4.py",S/"round4_map.py",S/"test_round4.py"])
    ]:
        for path in paths:
            name=path.relative_to(ROOT).as_posix()
            row=out.setdefault(name,dict(theorems=[],sha256=digest(path)))
            row["theorems"].append("T"+n)
    return out


def check(kit):
    rows=ledger(SPEC/"obligations.csv")
    actual=ledger(SPEC/"implementation.csv")
    need(set(actual)==set(rows),"unmapped obligations")
    base=ledger(kit/"obligations.csv")
    need(len(base)==48 and all(all(rows[key][f]==v for f,v in r.items() if v) for key,r in base.items()),"minimum ledger")
    table=contents(K/"extensions/Problem.kt")
    def enum(name):
        return set(re.findall(r"\w+",table.split("enum class "+name+" {")[1].split("}")[0].split(";")[0]))
    rules=enum("Rule")
    need(len(rules)==21 and rules<=rows.keys(),"Rule branch missing")
    need(enum("Domain")==set("DAGNode Literal NonLiteral Neg X F G And Or Imply Until RootClosure GlobalBody ResponseHoles".split()),"domains")
    need(enum("Trigger")==set("ALWAYS NON_LITERAL LABEL LEFT HOLES".split()),"triggers")
    oracle=ast.parse(contents(P/"extension_spec.py"))
    fixed=next(z.value for z in oracle.body if isinstance(z,ast.Assign) and getattr(z.targets[0],"id",None)=="FIXED")
    need(set(ast.literal_eval(fixed))==set("different imp future lhs rhs rhs_and and12".split()),"adapter grammar")
    need(len(next(n for n in oracle.body if isinstance(n,ast.ClassDef) and n.name=="Domain").body)==14,"oracle domains")
    ts=set(re.findall(r"\\claim\{(T\d+)\}",contents(ROOT/"theory/round4/extensions.tex")))
    need(ts=={f"T{i:02}" for i in range(1,15)},"theorems")
    proof=contents(ROOT/"proof-map.md")
    checker=contents(S/"verify_source_certificate.py")
    for k,row in actual.items():
        need(all(row.values()) and set(row["theorem"].split("/"))<=ts and row["theorem"]==rows[k]["theorem"],k)
        need(all("## "+n+"\n" in proof for n in row["theorem"].split("/")),k)
        need(all("def "+n+"(" in checker for n in row["checkerRule"].split()),k)
    # A new literal or branch in *either* compiler, adapter, execution engine,
    # consumer or independent oracle invalidates the reviewed reverse map.
    reverse=index()
    need(reverse==json.loads(contents(SPEC/"reviewed-files.json")),"code drift, review the rule map")
    need({t for row in reverse.values() for t in row["theorems"]}==ts,"reverse coverage")
    return dict(kit=len(base),rules=len(rules),obligations=len(rows),proofs=sorted(ts),files=len(reverse))


if __name__=="__main__":
    print(json.dumps(check(Path(sys.argv[1]))))
