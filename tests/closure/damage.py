"""Renew outer seals after a deliberate semantic error. Run on a disposable copy."""
import sys, json, hashlib, shutil, tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"scripts"))
from audit5.certificate import verify

def damage(req,run,timeout=60000):
    def load(p):return json.loads(p.read_bytes())
    def save(p,x):p.write_text(json.dumps(x)+'\n')
    def hashfile(p):return hashlib.sha256(p.read_bytes()).hexdigest()
    def change(x,key):
        if isinstance(x,dict):
            if key in x and x[key] is not None:
                z=x[key]
                x[key]=not z if type(z)==bool else z+1 if type(z)==int else z+["corruption"] if type(z)==list else "corruption"
                if key=="atNs":x[key]=10**20
                if key=="protocol":x[key]="prefix-cnf-3"
                return True
            return any(change(v,key) for v in x.values())
        return isinstance(x,list) and any(change(y,key) for y in x)
    def mutation(folder,group,key):
        if group=="cnf":
            p=next(folder.glob("step-*/*.cnf"))
            p.write_bytes(p.read_bytes()+b"1 0\n")
            return True
        for p in sorted(folder.rglob(group)):
            values=[json.loads(line) for line in p.read_bytes().splitlines()]
            if change(values,key):
                p.write_text("".join(json.dumps(v)+"\n" for v in values))
                return True
    verify(req,run,timeout_ms=timeout)
    results={}
    for group,keys in {
        "target.json":"pairs aliases reachable options truncated active hereditary required possible frontier",
        "queries.jsonl":"t mu locks cap assumptions after upper",
        "result.json":"proofIds excluded elapsedNs transfer parent",
        "command.json":"protocol build","intent.jsonl":"atNs","cnf":"bytes","request.json":"B"}.items():
        for key in keys.split():
            with tempfile.TemporaryDirectory() as tmp:
                folder=Path(tmp)/"trial"
                shutil.copytree(run,folder)
                if not mutation(folder,group,key):continue
                seal=load(folder/"end.json")
                for tag,name in [("result","result.json"),("events","events.jsonl"),("intent","intent.jsonl")]:
                    seal[tag+"Hash"]=hashfile(folder/name)
                seal["elapsedNs"]=load(folder/"result.json")["elapsedNs"]
                save(folder/"end.json",seal)
                try:verify(req,folder,timeout_ms=timeout)
                except Exception as exc:results[key]=[type(exc).__name__,str(exc)[:80]]
                else:raise AssertionError(key)
    return results
