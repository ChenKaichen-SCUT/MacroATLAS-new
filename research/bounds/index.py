"""Refine G5's file-based inventory to module-qualified theorem references."""
import csv
from pathlib import Path
from hashlib import sha256
import io

root=Path(__file__).resolve().parents[2]
directory=root/"spec/single"
source=root/"artifacts/bounds/validation/reverse.tsv"
hints={
"inference":{"":"06","count_bounds":"06 11","refine":"06 11","intervals":"06 11",
             "Analysis.conclude":"05 06 11 20","Context.finish":"05 06 11 20","normalize":"02 06",
             "roots":"02 06","Analysis.branch":"06 21","replay":"06 21","Analysis.activate":"06 10"},
"active_bounds":{"derive":"07 14 15","region":"07 20","floor":"05 20","optimistic":"07 20"},
"search":{"Run.exchange":"22 23 25","Run.begin_prefix":"08 16 22 23","Run.add":"23 25","Run.counted":"23 25",
          "Monitor":"22 23","Run.decide":"17 22 23 25","Run.execute":"03 06 16 19 20 21 26"},
"ReleaseSolver":{"":"22 23 25","solve":"17 22 23","load":"22 23","operation":"22 23 25"},
"active":{"predicate":"17 22","region":"07 20","ceiling":"07 18","accepts":"17 19","next_step":"21"},
"gates":{"Circuit.clauses":"22","Circuit.cnf":"22","Circuit.compare":"11","Circuit.at_least":"17"},
"certificate":{"verify.decide":"17 18 22 23","verify.exchange":"22 23 25","verify.witness":"04 05 19",
               "verify":"01 03 06 17 18 19 20 21 22 23 24 25 26"},
"model":{"clauses":"22","encoded":"22","validate_model":"04 08 22","allocation":"03 06"},
}


def generate():
    with (directory/"mapping.tsv").open(encoding="utf8") as file:
        forward={x["rule"]:x for x in csv.DictReader(file,delimiter="\t")}
    out=io.StringIO()
    with source.open(encoding="utf8") as f:
        reader=csv.DictReader(f,delimiter="\t")
        writer=csv.DictWriter(out,fieldnames=reader.fieldnames+["proof","nodes"],delimiter="\t",lineterminator="\n")
        writer.writeheader()
        for row in reader:
            file=root/row["file"]
            if sha256(file.read_bytes()).hexdigest()!=row["sha256"]: raise ValueError(file)
            h=hints.get(file.stem,{})
            prefix=max((x for x in h if row["function"]==x or row["function"].startswith(x+".")),key=len,default="")
            row["forward rules"]=h.get(prefix,row["forward rules"])
            matches=[forward[k] for k in row["forward rules"].split()]
            row["proof"]=" ".join(sorted({t for x in matches for t in x["proof section"].split()},key=lambda t:int(t[1:])))
            row["nodes"]=" | ".join(x["proof node or field"] for x in matches)
            writer.writerow(row)
    return out.getvalue().encode()


if __name__=="__main__":
    if (directory/"reverse.tsv").read_bytes()!=generate(): raise ValueError("stale proof references")
    print("reverse mapping matches the frozen producer and checker")
