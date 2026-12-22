"""Render the frozen derivation. No generated text or historical manuscript input."""
from pathlib import Path
import re
import subprocess
import sys

src=Path(__file__).resolve().with_name("derivation.md")
dest=Path(sys.argv[1]).resolve()
dest.mkdir(exist_ok=True,parents=True)
lines=[r"""\documentclass[11pt,a4paper]{article}
\usepackage[margin=26mm,headheight=15pt]{geometry}
\usepackage[T1]{fontenc}
\usepackage{lmodern,microtype,amsmath,amssymb,xcolor,fancyhdr}
\definecolor{ink}{HTML}{17354C}
\definecolor{greenblue}{HTML}{006762}
\pagestyle{fancy}\fancyhf{}
\fancyhead[L]{\small\color{greenblue}\sffamily MacroATLAS}
\fancyhead[R]{\small\color{ink}\sffamily Theory supplement}
\fancyfoot[R]{\small\sffamily\thepage}
\setlength{\parindent}{0pt}\setlength{\parskip}{7pt}
\raggedbottom
\setlength{\emergencystretch}{3em}
\widowpenalty=10000\clubpenalty=10000
\begin{document}"""]
symbols={"₀":r"$_0$","≤":r"$\leq$","≥":r"$\geq$","∎":r"$\blacksquare$","−":r"$-$",
         "∩":r"$\cap$","&":r"\&","{":r"\{","}":r"\}","_":r"\_","^":r"\textasciicircum{}",
         "<":r"$<$",">":r"$>$"}
for part in src.read_text(encoding="utf-8").strip().split("\n\n"):
    if part.startswith("~~~"):
        lines.append(r"""\[
          \exists Y_j.\ F_m\land\bigwedge_{h\le j}\Delta_h
          \land\bigwedge_{\ell\in A_j}\ell
          \quad\Longleftrightarrow\quad
          \mathrm{Base}_m(I)\land Q_j(I).
        \]""")
        continue
    s=re.sub(r"\[([^]]+)\]\([^)]+\)",r"\1",part)
    s="".join(symbols.get(c,c) for c in s)
    s=re.sub(r"\*\*(.+?)\*\*",r"\\textbf{\1}",s)
    s=s.replace("#S",r"\#S").replace(r"$<$=",r"$\le$").replace(r"$>$=",r"$\ge$")
    s=re.sub(r"^(R[0-9]+)\.",r"\\textbf{\\color{greenblue}\1.}",s)
    s=re.sub(r"\\_([A-Za-z0-9]+)",r"$_{\1}$",s)
    if s.startswith("# "):
        s=r"{\LARGE\sffamily\bfseries\color{ink} "+s[2:]+"}"
    elif s.startswith("## "):
        s=r"\section*{\sffamily\color{ink} "+s[3:]+"}"
    elif s.startswith("### "):
        s=r"\subsection*{\sffamily\color{greenblue} "+s[4:]+"}"
    lines.append(s)
tex=dest/"proof.tex"
tex.write_text("\n\n".join(lines)+"\n\\end{document}\n",encoding="utf-8")
subprocess.run(["pdflatex","-interaction=nonstopmode","-halt-on-error",tex.name],cwd=dest,check=True)
