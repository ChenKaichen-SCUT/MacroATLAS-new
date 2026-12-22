"""Bounded live registration or solver-free replay of the same raw evidence."""
from pathlib import Path
from collections import Counter
import ast,csv,json,os,shutil,sys,subprocess,platform
if not __debug__ or "PYTHONOPTIMIZE" in os.environ:raise SystemExit("assertions required")
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.extend(str(ROOT/sub) for sub in ("method","scripts","tests/bounds"))
from dispatch import FIXED,CHALLENGE,REG,macro,prepare,manifest,launch,safe,record,fresh
from independent import read,rows,raw,sha,same,check_manual
from audit5 import certificate
from snapshots import submitted
import atlas,attacks_live

def inventory():
    src={}
    for name in ["scripts","method/release","method/src/main","lib","pom.xml","spec/single","theory/single",
                 "tests/closure","tests/bounds","tests/single","artifacts/closure/baseline.json"]:
        path=Path(name)
        for p in sorted(path.rglob("*")) if path.is_dir() else [path]:
            if p.is_file() and "__pycache__" not in p.parts:
                src[str(p)]=sha(p.read_bytes())
    return src

def command(dest,key,*args,expect=0):
    logfile=dest/(key+".txt")
    with logfile.open("xb") as log:
        code=subprocess.run(args,stdout=log,stderr=subprocess.STDOUT).returncode
    record(dest,"commands.jsonl",dict(label=key,args=args,code=code))
    if code!=expect:
        print(logfile.read_text()[-1600:],flush=True)
        raise AssertionError((key,code))
    print("checked",key,flush=True)

def py(dest,key,file,*args,isolated=False):
    command(dest,key,"python3",*(["-I"] if isolated else []),"-B",file,*map(str,args))

def build(dest,old):
    assert ROOT==Path.cwd() and not (ROOT/"target").exists(),"use a clean export"
    dest.mkdir()
    (dest/"inventory.json").write_bytes(raw(inventory()))
    command(dest,"build","sh","scripts/build.sh")
    command(dest,"java","java","-version")
    command(dest,"maven","mvn","-version")
    command(dest,"python","python3","-VV")
    (dest/"host.txt").write_text(platform.platform())
    (dest/"review").mkdir()
    py(dest,"index","tests/single/index.py",old,dest/"review")
    shutil.copyfile("spec/single/closure-map.tsv",dest/"proof-map.tsv")
    for name in ("specialization-audit.tsv","reverse.tsv"):
        shutil.copyfile(dest/"review/closure"/name,dest/name)
    assert {x["obligation"] for x in csv.DictReader((dest/"proof-map.tsv").open(),delimiter="\t")}=={f"T{i:02d}" for i in range(1,13)}

def offline_units(dest,kit):
    fixtures="tests/bounds/fixtures"
    for name in ("truth","cells","semantics"):
        py(dest,name,"tests/single/"+name+".py",*([fixtures] if name!="semantics" else []))
    command(dest,"structural","python3","-B","-c","import validate;validate.structural();validate.gates_check()")
    py(dest,"rules","tests/closure/structure.py",kit)
    py(dest,"until","tests/closure/until.py")
    py(dest,"segments","tests/closure/segments.py",kit)
    plan=dest/"kit-plan.json"
    plan.write_bytes(raw({name[:-6].split("/")[-1]:[str(kit/name),None] for name in REG["kit"] if name.endswith(".trace")}))
    py(dest,"manual","tests/closure/independent.py",plan,dest/"manual.json",kit/"expectations.json",isolated=True)

def dispatch_live(out,kit,commit,old):
    os.environ["ATLAS"]=str(Path(os.environ["ATLAS"]).resolve())
    out.mkdir()
    dest=out/"review"
    build(dest,old)
    kit_copy=out/"kit"
    for name,h in REG["kit"].items():
        b=safe(kit/name)
        assert sha(b)==h
        path=kit_copy/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(b)
    # Derive the seed only now. Registration is immutable within this output.
    prepare(out,kit_copy,"final",commit)
    offline_units(dest,kit_copy)
    macro(out,kit_copy,"final",commit)
    seq=["python3","-B","tests/bounds/isolation.py",str(out/"worker")]
    row=dict(stage="final",candidate=commit,engine="worker",task="isolation",source="synthetic protocol",
             sha256=sha(Path(seq[2]).read_bytes()),cold=0)
    assert launch(out,row,seq)==0
    atlas.probe(out,commit)
    review(out,dest)

def verify_list(out):
    plan=read(out/"plan.json")
    assert plan["stage"]=="final" and plan["seed"]==fresh(plan["candidate"])[0]
    names=FIXED+CHALLENGE
    same(plan["names"],names)
    cases=manifest(out/"kit",plan["candidate"],"final")
    same(plan["hashes"],{k:sha(v) for k,v in cases.items()})
    assert sorted(x.name for x in (out/"requests").iterdir())==sorted(k+".trace" for k in cases)
    for k,b in cases.items():assert b==safe(out/"requests"/(k+".trace"))
    same(sorted(p.name for p in (out/"runs").iterdir()),sorted(names))
    expected=[("macro",x) for x in names]+[("worker","isolation")]+[("ATLAS",k) for k in REG["budget"]["original"]]
    starts=rows(out/"registered.jsonl")
    exits=rows(out/"exits.jsonl")
    same([(x["engine"],x["task"]) for x in starts],expected)
    for x,y in zip(starts,exits,strict=True):
        same(x,{k:y[k] for k in x})
        assert x["candidate"]==plan["candidate"] and x["cold"]==0 and x["stage"]=="final"
        assert y["code"]==0 or (x["engine"]=="ATLAS" and y["code"]>0)
        assert (out/y["log"]).is_file()
        if y["engine"]=="macro":
            cmd=x["command"]
            same(cmd[:4],["python3","-B","scripts/solve_extensions.py","--request"])
            assert Path(cmd[4]).name==x["task"]+".trace" and Path(cmd[6]).name==x["task"]
            assert cmd[-2:]==["--timeout-ms","30000"]
        if x["engine"]!="worker":assert x["sha256"]==plan["hashes"][x["task"].split("-")[0]]
    return plan,exits

def worker(out):
    log=(out/"logs/worker-isolation.txt").read_text().splitlines()
    payload=[x for x in log if x.startswith("['")]
    seq=[ast.literal_eval(x[x.rfind("{"):])["status"] for x in payload]
    assert seq==["OK","SAT","SAT","UNSAT","SAT","OK","UNSAT","SAT","OK"]
    assert sum(x.startswith("['ASK'") for x in payload)==6
    return seq

def constrained(out,key,r):
    steps=r["steps"]
    m=[x["m"] for x in steps]
    gains=[x["gains"] for x in steps]
    if key in ("N02","N06","D01","D02","D03"):
        assert not sum(x["byKind"]["LEVEL"][0] for x in steps)
    if key in ("N02","N06"):
        assert m==[2 if key=="N02" else 1] and steps[0]["D_lb"]==int(key=="N06") and steps[0]["E_lb"]==2
    if key=="D01":assert m==[1,2] and gains==[None,[-2]]
    if key=="D02":assert m==[1,2,3] and gains==[None,None,[-3]] and steps[-1]["outside"]["reason"]=="BOUND"
    if key=="D03":assert m==[2,3] and gains==[None,[-4]] and steps[-1]["D_lb"]==1
    if key=="D04":assert gains==[[0,-1],[1,-2]]
    if key=="D05":
        assert gains==[[0,-1],[0,-1],[1,-3]] and steps[1]["inherited"]
        assert steps[1]["kAfter"]==steps[1]["kBefore"]
    if key=="D06":assert gains==[[-1],[0]]
    if key=="D07":assert any(x["inherited"] for x in steps) and steps[0]["outside"]["upper"][0] is None
    if key=="D08":assert r["status"]=="UNSAT" and steps[-1]["kAfter"]==steps[-1]["C"]
    if key=="locks":
        assert len(m)==1 and r["appendBatches"]>=1 and r["actualCalls"]>=3
        queries=rows(out/"runs"/key/"step-1-1/queries.jsonl")
        assert any(not a["candidate"] and b["candidate"] and b["cursor"]>a["cursor"]
               and b["query"]["locks"]!=a["query"]["locks"] for a,b in zip(queries,queries[1:]))

def metrics(out,key,r,byte):
    obs=read(out/"profiles"/(key+".json"))
    c=Counter(obs["counts"])
    n=len(r["steps"])
    events=rows(out/"runs"/key/"events.jsonl")
    positives=sum(x.get("status")=="SAT" for x in events)
    batches=r["appendBatches"]
    inherits=sum(x["inherited"] for x in r["steps"])
    assert c["wire/BEGIN"]==c["construct"]==c["wire/END"]==n==r["solverInstances"]==r["baseBuilds"]==r["baseLoads"]
    assert c["wire/APPEND"]==batches and c["wire/ASK"]==r["actualCalls"]
    assert c["Circuit.cnf"]==c["verify_segment"]==n+batches==len(obs["segmentNs"])
    assert all(c["hot/"+k]==positives for k in ("Circuit.evaluate","Run.check_sat","verify","classify","recover"))
    assert c["hot/Circuit.cnf"]==c["hot/Circuit.clauses"]==0
    assert c["inherit/verify"]==inherits and c["verify"]==inherits+positives
    same(obs["intervals"],[[x[k] for k in ("low","high","count","length")] for st in byte for x in st["segments"]])
    return dict(task=key,prefixes=n,appends=batches,segments=c["verify_segment"],asks=r["actualCalls"],sat=positives,
        evaluation=c["hot/Circuit.evaluate"],hotCNF=c["hot/Circuit.cnf"],hotClauseScans=c["hot/Circuit.clauses"],
        graph=c["hot/verify"],inherited=c["inherit/verify"],observedSegmentNs=sum(obs["segmentNs"]),
        full=all(st["base"]["full"] for st in byte),maxInputs=max(st["base"]["inputs"] for st in byte))

def save_table(path,seq):
    with path.open("w") as fp:
        writer=csv.DictWriter(fp,fieldnames=seq[0].keys(),delimiter="\t",lineterminator="\n")
        writer.writeheader()
        writer.writerows(seq)

def diagnostics(out,key,r):
    result=[]
    for st in r["steps"]:
        ix=st["step"]
        m=st["m"]
        qs=rows(out/"runs"/key/f"step-{ix}-{m}"/"queries.jsonl")
        area=qs[0]["region"]
        desc=[(q["query"]["kind"],q["query"]["threshold"],q["action"],q["status"]) for q in qs]
        result.append(dict(task=key,m=m,k=[st["kBefore"],st["kAfter"]],MDE=[st[k+"_lb"] for k in "MDE"],
            localME=[area["mu"],area["edge"]],queryUpper=area["upper"],levelUpper=[x["initial"] for x in st["locks"]],
            queries=desc,ASK=st["calls"],gains=st["gains"],outside=st["outside"]["upper"],reason=st["outside"]["reason"]))
    return result

def selfcheck(out,dest):
    from copy import deepcopy
    from tempfile import TemporaryDirectory
    from audit5.source import Invalid
    rejected=[]
    def must_fail(key,fn):
        try:fn()
        except (AssertionError,Invalid,FileNotFoundError,ValueError):rejected.append(key)
        else:raise AssertionError("unprotected "+key)
    good=read(dest/"manual.json")
    manual=read(out/"kit/expectations.json")
    check_manual(good,manual)
    must_fail("missing",lambda:check_manual(dict(list(good.items())[1:]),manual))
    wrong=deepcopy(manual)
    wrong["cases"][0]["expected_status"]="UNSAT"
    must_fail("flipped reference in memory",lambda:check_manual(good,wrong))
    must_fail("missed hook",lambda:attacks_live.demand_hit(b"ok",b"ok"))
    premature=deepcopy(good)
    premature["D02"]["prefixes"]=premature["D02"]["prefixes"][:2]
    must_fail("prefix only",lambda:check_manual(premature,manual))
    with TemporaryDirectory() as td:
        temp=Path(td)
        d=temp/"altered"
        shutil.copytree(out/"runs/D01",d)
        file=next(d.glob("step-2-*/queries.jsonl"))
        history=rows(file)
        history[0]["status"]="UNSAT"
        file.write_bytes(b"".join(raw(x)+b"\n" for x in history))
        must_fail("decision",lambda:certificate.verify(out/"requests/D01.trace",d,timeout_ms=30000))
        alias=temp/"other.trace"
        alias.symlink_to(out/"requests/D01.trace")
        must_fail("symlink",lambda:safe(alias))
        must_fail("child exit",lambda:command(temp,"exit","python3","-c","raise SystemExit(7)"))
    assert len(rejected)==7
    return rejected

def review(out,dest):
    plan,exits=verify_list(out)
    names=plan["names"]
    checked={}
    for name in names:
        req=out/"requests"/(name+".trace")
        run=out/"runs"/name
        result=certificate.verify(req,run,timeout_ms=30000,exhaustive=True)
        same(result,read(out/"logs"/("audit-"+name+".txt")))
        checked[name]=result
    print("certificates",len(checked),flush=True)
    actual=submitted(out,names)
    (dest/"bytes.json").write_bytes(raw(actual))
    manual=read(dest/"manual.json")
    check_manual(manual,read(out/"kit/expectations.json"))
    mechanisms=[]
    diag=[]
    for row in exits:
        name=row["task"]
        if row["engine"]=="worker":
            row.update(responses=worker(out),asks=6,sessions=1)
            continue
        if row["engine"]=="ATLAS":continue
        run=out/"runs"/name
        r=read(run/"result.json")
        if name in manual:same(actual[name]["prefixes"],manual[name]["prefixes"])
        if name=="D05":
            table=actual[name]["prefixes"]
            assert table[2]["feasible"]>table[1]["feasible"]
        constrained(out,name,r)
        met=metrics(out,name,r,actual[name]["actual"])
        mechanisms.append(met)
        diag.extend(diagnostics(out,name,r))
        row.update(requestHash=r["requestHash"],envelope=sha((run/"request.json").read_bytes()),
                   prefixRecords=r["steps"],backendInstances=r["solverInstances"],logical=r["logicalQueries"],
                   verified=r["verifiedCalls"],asks=r["actualCalls"],diagnostic=r["diagnostic"],result=checked[name],
                   coverage="all-projections" if met["full"] else "all-source-graphs")
    full=[x["task"] for x in mechanisms if x["full"]]
    assert {"D01","D07","V01","A06"}<=set(full)
    save_table(dest/"mechanisms.tsv",mechanisms)
    save_table(dest/"decisions.tsv",diag)
    py(dest,"shared-model","tests/closure/break_shared.py",out/"kit",dest/"shared")
    py(dest,"missing-graphs","tests/closure/negative.py",out/"kit",dest/"shared",out/"runs",isolated=True)
    py(dest,"attacks","tests/closure/attacks_live.py",out,dest/"mutations.json")
    py(dest,"faults","tests/closure/failures.py",out,dest/"failures.json")
    original=atlas.inspect(out,dest)
    for row in exits:
        if row["engine"]=="ATLAS":
            obs=original[row["task"]]
            row.update(attempted=obs["attempted"],result=obs["observation"]["status"],comparison=obs["axes"])
        record(dest,"calls.jsonl",row)
    checks=selfcheck(out,dest)
    totals={k:sum(x[k] for x in mechanisms) for k in list(mechanisms[0])[1:-2]}
    until=[dict(z) for z in csv.DictReader((dest/"until.txt").open(),delimiter="\t")]
    assert len(until)==15
    coverage=dict(candidate=plan["candidate"],seed=plan["seed"],macro=len(mechanisms),original=len(original),
         protocol=worker(out),full=full,counts=totals,manual=len(manual),selfTest=checks,
         mutations=len(read(dest/"mutations.json")),faults=len(read(dest/"failures.json")["faults"]),
         workerAsks=6,inventoryHash=sha(raw(inventory())),cold=0)
    same(read(dest/"inventory.json"),inventory())
    (dest/"summary.json").write_bytes(raw(coverage))
    print("scoped verification",coverage,flush=True)

def main():
    os.environ.update(PYTHONDONTWRITEBYTECODE="1",PYTHONPATH=os.pathsep.join(
       str(ROOT/x) for x in ("method","scripts","tests/bounds")))
    mode,*args=sys.argv[1:]
    if mode=="run":
        kit,out,old,commit=args
        dispatch_live(Path(out).absolute(),Path(kit).absolute(),commit,Path(old).absolute())
    elif mode=="replay":
        out,dest,old=[Path(x).absolute() for x in args]
        build(dest,old)
        same(read(out/"review/inventory.json"),inventory())
        offline_units(dest,out/"kit")
        review(out,dest)
        for file in ("manual.json","summary.json","mechanisms.tsv","calls.jsonl","comparison.tsv","comparison.json",
                     "proof-map.tsv","specialization-audit.tsv","reverse.tsv","decisions.tsv","bytes.json","until.txt",
                     "shared/negative.json","mutations.json","failures.json"):
            assert (dest/file).read_bytes()==(out/"review"/file).read_bytes(),file
        print("clean rebuild, independent replay, reports byte-identical")
    else:raise ValueError("run or replay")

if __name__=="__main__":main()
