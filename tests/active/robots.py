"""One external command per whitelisted raw trace. No answer data goes to the child."""
from hashlib import sha256
from pathlib import Path
import json,sys,subprocess,os,time,traceback

ALLOW={
    "RA":("RAtrace/final21.trace","af03be7fbc2397df523c58e05c2defaa7a4b05c8c6eb92cfb3f3ad1f82887619",2050,11,[5,8]),
    "RR":("RRtrace/order.trace","8d2432b2486743e83d897ec36aea2cc3fd34384dcb4fa6fba9fe4106670853a1",1026,10,[4,8])}
OPTIONS=dict(b=None,semantics="atlas-release",engine="macro",scopePolicy="final-scope",materialization="progressive",
             firstQuotient="on",sampleQuotient="on",search="guided",reuse="both",stopRule="enhanced",stride=1,
             smtSession="fresh",blockWidth="narrow",timeCircuit="classic",expected=False,findAny=False)
LIMITS=dict(PORT_BITS=1000000,MATRIX_BYTES=33554432,GATE_LIMIT=2000000)
PY=[sys.executable,"-I","-B"]


def write(path,obj):
    path.write_text(json.dumps(obj,indent=2,sort_keys=True)+"\n")


def read(path):
    return json.loads(path.read_bytes())


def call(directory,name,args):
    print(name,*args,flush=True)
    since=time.monotonic_ns()
    with (directory/(name+".log")).open("xb") as log:
        p=subprocess.run(args,stdout=log,stderr=subprocess.STDOUT)
    write(directory/(name+".command.json"),dict(args=args,code=p.returncode,wallNs=time.monotonic_ns()-since))
    p.check_returncode()


def validate(directory,request,k,run,output):
    _,h,B,budget,score=ALLOW[k]
    assert sha256(request.read_bytes()).hexdigest()==h
    r=read(run/"result.json")
    assert (r["engine"],r["fallback"],r["protocol"],r["options"],r["limits"])==("macro",False,"release-active-v1",OPTIONS,LIMITS)
    assert (r["status"],r["objective"],r["domain"],r["scopeSequence"])==("OPTIMAL",score,"COMPLETE@final-scope",[B])
    token=request.read_bytes().split(b"---",5)[3].strip().decode("ascii")
    assert token==str(budget) and B==3+(1<<budget)-1
    assert (r["budget"],r["effectiveScope"],r["B"],r["sourceHash"])==(token,B,B,h)
    assert r["timeoutMs"]==120000 and r["elapsedNs"]<=120_000_000_000 and r["uncovered"]==[]
    steps=r["scopes"][0]["rounds"]
    assert all(steps[-1]["outside"][s]["reason"]=="BOUND" for s in "XY")
    for step in steps:
        assert step["preflight"]["w"]==3+step["m"]<B
    call(directory,"verify-"+k,PY+["scripts/verify_source_certificate.py","--config",str(directory/"options.json"),
         "--timeout-ms","120000","--request",str(request),"--run",str(run),"--out",str(output)])
    v=read(output/"checked.json")
    assert v["proofLevel"]=="conditional-on-decisions" and v["calls"]==v["models"]==r["actualCalls"]>0
    assert v["verificationScope"]=="external-invocation"
    print(k,score,r["actualCalls"],[(z["m"],z["b"],z["method"]) for z in steps],flush=True)


def run(kit,folder,review=None):
    assert __debug__
    for k,v in LIMITS.items():assert int(os.getenv("MACROATLAS_"+k,v))==v
    directory=review or folder
    directory.mkdir(parents=True)
    traces={}
    for name,(file,h,*_) in ALLOW.items():
        request=Path("datasets/original/robot")/file
        assert sha256(request.read_bytes()).hexdigest()==h
        traces[name]=request
    write(directory/"options.json",OPTIONS)
    write(directory/"whitelist.json",{k:list(x[:2]) for k,x in ALLOW.items()})
    failures=[]
    for name,request in traces.items():
        dest=folder/name
        try:
            if not review:
                call(directory,"solve-"+name,PY+["scripts/solve_extensions.py","--request",str(request),"--output",str(dest),
                    "--semantics","atlas-release","--scope-policy","final-scope","--engine","macro",
                    "--materialization","progressive","--search","guided","--reuse","both",
                    "--stop-rule","enhanced","--first-quotient","on","--sample-quotient","on",
                    "--block-width","narrow","--time-circuit","classic","--timeout-ms","120000"])
            validate(directory,request,name,dest,directory/("verified-"+name))
        except Exception:
            traceback.print_exc()
            failures.append(name)
    assert not failures,failures
    call(directory,"independent",PY+[str(kit/"tools/check_robot.py"),str(Path.cwd()),
         "--ra",str(folder/"RA/result.json"),"--rr",str(folder/"RR/result.json")])
    for k,t in read(directory/"independent.log").items():
        assert t["witness"]["verified"] and t["witness"]["objective"]==ALLOW[k][-1]


if __name__=="__main__":run(*map(Path,sys.argv[1:]))
