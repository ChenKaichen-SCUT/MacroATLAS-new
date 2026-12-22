"""Map the table in both directions, with actual function ranges and hashes."""
import ast,csv,sys,hashlib,collections
from pathlib import Path

root=Path(__file__).resolve().parents[2]
dest=Path(sys.argv[1])
rows=list(csv.DictReader((root/"spec/active/mapping.tsv").open(),delimiter="\t"))
target={r["id"] for r in rows}
assert target=={f"A{i:02d}" for i in range(1,14)} and len(rows)==13
refs=collections.defaultdict(list)
for row in rows:
    for role in ("producer","checker"):
        for ref in row[role].split():refs[role,ref].append(row["id"])


def closure(k,seen):
    assert k not in seen
    if k!="original":
        for parent in rows[int(k[1:])-1]["dependencies"].split():
            closure(parent,seen|{k})


closure("A13",set())
with dest.open("w",newline="") as stream:
    w=csv.writer(stream,delimiter="\t",lineterminator="\n")
    w.writerow(["side","function","file","lines","rules","sha256"])
    for (role,key),ids in sorted(refs.items()):
        module,*parts=key.split(".")
        if module=="ReleaseEntry":
            file=root/"method/src/main/kotlin/cmu/s3d/ltl/extensions/ReleaseEntry.kt"
            data=file.read_bytes()
            assert b"fun dispatch(" in data
            lines="1-"+str(len(data.splitlines()))
        else:
            folder="scripts" if module in ("solve_extensions","verify_source_certificate") else (
                "method/release" if role=="producer" else "scripts/audit5")
            file=root/folder/(module+".py")
            data=file.read_bytes()
            node=ast.parse(data)
            for part in parts:
                node,=[item for item in node.body if getattr(item,"name",None)==part]
            lines=f"{node.lineno}-{node.end_lineno}"
        w.writerow([role,key,file.relative_to(root).as_posix(),lines," ".join(ids),hashlib.sha256(data).hexdigest()])
print(len(rows),"obligations",len(refs),"entry or function links")
