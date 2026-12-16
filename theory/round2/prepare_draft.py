"""Build the R2 manuscript exclusively from the immutable R1 draft and current TeX."""
import argparse
from pathlib import Path

HERE=Path(__file__).resolve().parent
OLD=HERE.parents[1]/"paper-extensions-draft"
NEW=HERE.parents[1]/"paper-round2"


def sources():
    old=(OLD/"main.tex").read_text(encoding="utf8")
    def block(a,b):
        if old.count(a)!=1 or old.count(b)!=1:
            raise ValueError("unexpected baseline structure")
        return old[old.index(a):old.index(b)].strip()
    pre=old[:old.index(r"\begin{document}")]
    pre=pre.replace("screen,review,anonymous","screen,review,anonymous,nonacm")
    pre=pre.replace(r"\setcopyright{acmlicensed}",r"""\setcopyright{none}
\settopmatter{printacmref=false}
\renewcommand\footnotetextcopyrightpermission[1]{}
\setlength{\emergencystretch}{1em}""")
    related=block(r"\section{Related Work}",r"\section{Conclusion}")
    related=related[:related.index("% SOURCE 144")]+r"""Our first grouping acts on arbitrary infinite words. A second grouping compares actions on arbitrary child vectors on the normalized lassos in the sample. Both preserve state endpoints, emptiness, required root information and saturated counts. This permits substitution deep inside an identity-sensitive DAG.

"""+related[related.index("% SOURCE 145"):]
    related=related.replace("adaptation tasks; MacroATLAS","adaptation tasks. MacroATLAS")
    history=block(r"\section{Experimental Design}",r"\section{Related Work}")
    history=history.replace(r"\section{Experimental Design}",r"""\section{Historical experimental design}
\noindent\textbf{Version boundary.} Appendices A--C archive the earlier fixed-binary-budget study, its original weighted MaxSAT configuration and the separately identified strong-Until checks. The 623 inputs, RQ1--RQ4 and discussion figures here describe that historical implementation. The current decision procedure and reuse mechanisms have not been evaluated in that performance campaign.
""").replace(r"\section{Experimental Results}",r"\section{Historical results and separate Until checks}")
    history=history.replace(r"\section{Discussion}",r"\section{Discussion of the historical measurements}")
    a=history.index("Beyond this implemented specialization")
    b=history.index("\n",a)
    history=history[:a]+"The present guarantee is limited to the compiled fragment."+history[b:]
    parts=[pre,r"\begin{document}",(HERE/"article-opening.tex").read_text(encoding="utf8"),
           r"\input{manuscript-extension}",related,(HERE/"article-evidence.tex").read_text(encoding="utf8"),
           r"\clearpage",r"\appendix",history,r"\clearpage",r"\bibliographystyle{ACM-Reference-Format}",
           r"\bibliography{acmart}",r"\end{document}"]
    body="\n\n".join(t.strip() for t in parts)+"\n"
    body="\n".join(line.rstrip() for line in body.splitlines())+"\n"
    result={"main.tex":body.encode(),"manuscript-extension.tex":(HERE/"manuscript-extension.tex").read_bytes()}
    for name in ("acmart.cls","acmart.bib"):
        result[name]=(OLD/name).read_bytes()
    for fig in (OLD/"figures").glob("*.pdf"):
        if fig.stem!="macro-skeleton":
            result["figures/"+fig.name]=fig.read_bytes()
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--check",action="store_true",help="require byte-identical generated sources")
    args=parser.parse_args()
    for name,data in sources().items():
        dst=NEW/name
        if args.check:
            if dst.read_bytes()!=data:
                raise RuntimeError(f"generated source diverged: {name}")
        else:
            dst.parent.mkdir(parents=True,exist_ok=True)
            dst.write_bytes(data)
        print(name)
