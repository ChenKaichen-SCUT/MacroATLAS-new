"""Assemble a new manuscript outside the checkout. Preserve the archival input."""
from pathlib import Path
import sys,shutil

here=Path(__file__).resolve().parent
base=here.parent/"paper-round6"
target=Path(sys.argv[1]).resolve()
target.mkdir(parents=True)
for name in ("acmart.bib","acmart.cls","related.tex"):
    shutil.copyfile(base/name,target/name)


def text(dir,name):
    return (dir/(name+".tex")).read_text(encoding="utf8")


def put(name,s):
    (target/(name+".tex")).write_bytes(s.encode())


main=text(base,"main")
main=main.replace("We prove two results.","We prove two preservation results.")
main=main.replace("A second implementation enumerates",
    "Progressive layouts vary the number of physical slots and the reachable binary prefix while keeping the original object allocation fixed. Two independently bounded regions account for all omitted points. A second implementation enumerates")
main=main.replace(r"\input{validation}",r"\input{evidence}"+"\n"+r"\input{validation}")
main=main.replace("This separation permits exact constrained learning",
                  "Exact bounds on both unexamined regions also let a small representation certify the original domain. This separation permits exact constrained learning")
put("main",main)
put("method",text(base,"method").replace("width from the policy and available real slots",
                                          "width from the policy and semantic capacity")
    .replace("M=B_s-n","C=B_s-n").replace("0,M-d+1","0,C-d+1")+"\n"+text(here,"method"))
put("evidence",text(here,"evidence")+"\n")
put("validation",text(base,"validation").replace("Correctness evidence and limits","Earlier validation and compatibility limits")
    .replace("Only the search through its last deadline check is time limited, so process cleanup may extend the total elapsed time.",
             "The earlier protocol could finish cleanup after its last deadline check. The active protocol checks the recorded duration after cleanup.")
    .replace("Current targeted checks.","Earlier targeted checks."))
