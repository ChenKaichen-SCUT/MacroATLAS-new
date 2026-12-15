"""Prepare an optional, separate ACM draft from the editable strong-Until manuscript."""
import argparse
from hashlib import sha256
from pathlib import Path
import shutil

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--source",type=Path,required=True)
parser.add_argument("--output",type=Path,required=True,help="a new sibling of the manuscript directory")
args = parser.parse_args()
src,out = args.source.resolve(),args.output.resolve()
if out.parent != src.parent or out.exists():
    parser.error("choose a fresh sibling, preserving the original")
raw = (src/"main.tex").read_text(encoding="utf8")
start = raw.index(r"\begin{algorithm}[!htbp]")
end = raw.index(r"\end{algorithm}",start)+len(r"\end{algorithm}")
assert r"\label{alg:macro-search}" in raw[start:end] and r"\label{lem:until}" in raw
doc = raw[:start]+r"\input{manuscript-extension}"+raw[end:]


def insert(marker, text):
    global doc
    if doc.count(marker)!=1:
        raise ValueError(f"ambiguous manuscript marker {marker}")
    doc = doc.replace(marker,text+marker)


insert("In the original evaluation of 623",
       "We also prove complete search under a size bound alone, with compositional count constraints "
       "and lexicographic optimization of ordered repair and operator counts. ")
insert(r"\section{Experimental Design}",r"""
The extended ATLAS-B baseline applies the same lexicographic decisions to
the reachable explicit DAG. It computes counts and ordered relations
directly from its vertices and child fields, with partial bindings for
optional identities. Restoring the original operator alphabets changes
the input suite. The solver remains the matched bounded baseline.

""")
insert(r"\section{Data Availability}",r"""
Theorem~\ref{thm:complete-lex} also covers adaptive complete search,
count-aware fibers and ordered multi-level repair. This extension has
separate small-domain correctness checks. Its performance on the full
benchmark remains unmeasured.

""")
doc = doc.replace(r"\pi\in\{L,R\}",r"\pi\in\{C,L,R\}")
out.mkdir()
for name in ("acmart.cls","acmart.bib"):
    shutil.copy2(src/name,out/name)
shutil.copytree(src/"figures",out/"figures")
shutil.copy2(Path(__file__).with_name("manuscript-extension.tex"),out/"manuscript-extension.tex")
(out/"main.tex").write_text(doc,encoding="utf8")
for path in [src/"main.tex",src/"main.pdf",out/"main.tex",out/"manuscript-extension.tex"]:
    print(sha256(path.read_bytes()).hexdigest(),path)
