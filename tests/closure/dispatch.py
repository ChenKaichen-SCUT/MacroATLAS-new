"""Sole registry for learning requests in this acceptance."""
import json,sys,hashlib,subprocess,os,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
REG=json.loads((ROOT/"artifacts/closure/baseline.json").read_bytes())
FIXED=REG["budget"]["fixed"]
DEV=["D01","D07","locks","A06"]
CHALLENGE=["fresh"+str(i) for i in range(4)]
sha=lambda b:hashlib.sha256(b).hexdigest()
def fresh(commit):
    seed=sha(("closure/"+commit).encode())[:32]
    choices=iter(bytes.fromhex(seed)[::-1])
    def pick(*xs):return xs[next(choices)%len(xs)]
    def trace(n,q,ops,program,negative=True):
        def row(b):return ";".join([",".join([b]*n)]*pick(1,2,3))+"::0"
        return "\n---\n".join([row("1"),row("0") if negative else "",ops,f"[{q}]","",program+"\n"]).encode()
    op,label=pick(("|","Or"),("->","Imply"))
    a=trace(2,1,op,"fact { root in "+label+" root.l=x0 root.r="+pick("x0","x1")+" }",False)
    op=pick("G","X")
    name="local"+str(next(choices))
    fn="visit"+str(next(choices))
    b=trace(1,2,op,f"pred {fn}[v:DAGNode] {{ all {name}:childrenAndSelfOf[v] | {name} in Literal+{op} }} fact {{ root in {op} {fn}[root] }}")
    u,v=pick(("G","X"),("F","G"),("X","F"))
    c=trace(1,2,u+","+v,f"fact {{ root in {u}+{v} }} soft[4] fact {{ some {v} }} soft[2] fact {{ root in {u} }}")
    alias=pick("one sig child extends parent {}","")
    d=trace(1,1,"&",f"one sig parent extends And {{}} {alias} fact {{ root=x0 parent.l=x0 parent.r=x0 }}")
    return seed,dict(zip(CHALLENGE,[a,b,c,d]))

def safe(path):
    assert path.is_file() and path.absolute()==path.resolve() and "datasets" not in path.parts,path
    return path.read_bytes()

def manifest(kit,commit,stage):
    cases={}
    for file,h in REG["kit"].items():
        b=safe(kit/file)
        assert sha(b)==h,file
        if file.startswith("examples/"):cases[Path(file).stem]=b
    assert len(cases)==27
    sys.path.insert(0,str(ROOT/"tests/bounds"))
    from validate import CUSTOM
    cases["locks"]=CUSTOM["locks"].encode()
    if stage=="final":
        seed,challenge=fresh(commit)
        cases.update(challenge)
    return cases

def record(out,name,row):
    with (out/name).open("ab") as f:f.write(json.dumps(row,sort_keys=True).encode()+b"\n")

def launch(out,row,command,env=None,limit=40):
    log=out/"logs"/(row["engine"]+"-"+row["task"]+".txt")
    with log.open("xb") as f:
        row.update(command=command)
        record(out,"registered.jsonl",row)
        start=time.monotonic_ns()
        proc=subprocess.Popen(command,env=env,stdout=f,stderr=subprocess.STDOUT)
        row["pid"]=proc.pid
        try:code=proc.wait(timeout=limit)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            code=-1
        row.update(processNs=time.monotonic_ns()-start,code=code,log=log.relative_to(out).as_posix())
        record(out,"exits.jsonl",row)
        return code

def prepare(out,kit,stage,commit):
    assert stage in ("development","final") and len(commit)==40
    cases=manifest(kit,commit,stage)
    for directory in ("requests","runs","profiles","logs"):(out/directory).mkdir()
    names=DEV if stage=="development" else FIXED+CHALLENGE
    assert len(names)==len(set(names))==(4 if stage=="development" else 22)
    for name,b in cases.items():(out/"requests"/(name+".trace")).write_bytes(b)
    (out/"plan.json").write_text(json.dumps(dict(stage=stage,candidate=commit,names=names,
         seed=fresh(commit)[0] if stage=="final" else None,hashes={k:sha(v) for k,v in cases.items()})))
    return cases

def macro(out,kit,stage,commit):
    cases=manifest(kit,commit,stage)
    names=DEV if stage=="development" else FIXED+CHALLENGE
    for name in names:
        req=out/"requests"/(name+".trace")
        assert safe(req)==cases[name]
        run=out/"runs"/name
        origin="fixture" if name=="locks" else "challenge" if name in CHALLENGE else "kit"
        row=dict(stage=stage,candidate=commit,engine="macro",task=name,source=origin,sha256=sha(cases[name]),cold=0)
        cmd=["python3","-B","scripts/solve_extensions.py","--request",str(req),"--output",str(run),"--timeout-ms","30000"]
        rc=launch(out,row,cmd,dict(os.environ,PYTHONPATH=str(ROOT/"tests/closure/observer")))
        if rc:
            print((out/row["log"]).read_text(),flush=True)
            raise AssertionError(row)
        r=json.loads((run/"result.json").read_bytes())
        print(name,r["status"],r["objective"],r["actualCalls"],flush=True)
        assert r["status"] in ("OPTIMAL","UNSAT")
        cmd=["python3","-I","-B","scripts/verify_source_certificate.py","--request",str(req),"--run",str(run),"--timeout-ms","30000","--exhaustive"]
        with (out/"logs"/("audit-"+name+".txt")).open("xb") as f:
            subprocess.run(cmd,check=True,stdout=f,stderr=subprocess.STDOUT)
