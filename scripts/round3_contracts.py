"""Black-box fixed-scope and legacy routes, including the exact emitted Alloy texts."""
import json,sys,os,subprocess
from pathlib import Path
from round3_graphs import save,ROOT
from round2_random import invoke


def run(out,kit):
    out.mkdir()
    jar=ROOT/"lib/AlloyMax-1.0.3.jar"
    cp=os.pathsep.join(["target/classes","target/test-classes",str(jar),
                        (ROOT/"target/runtime-classpath.txt").read_text().strip()])
    def launch(tag,cmd,cwd=ROOT):
        with (out/(tag+".log")).open("w") as log:
            print(json.dumps(list(map(str,cmd))),file=log,flush=True)
            rc=subprocess.call(cmd,cwd=cwd,stdout=log,stderr=subprocess.STDOUT,timeout=120)
            print("exit",rc,file=log)
            assert rc==0,tag
    rows={}
    expected={}
    for case,v in [("P6",1),("P7",2),("T19",1),("T21",None)]:
        file=kit/"cases"/(case+".trace")
        B=json.loads(file.with_suffix(".json").read_bytes())["B"]
        for kind in ["cli","experiment","main","emit"]:
            for engine in (["macro"] if kind=="cli" else ["macro","atlas-b","oracle"] if kind=="main" else ["macro","atlas-b"]):
                tag="-".join([case,kind,engine])
                path=out/tag
                cmd=["java","-Djava.library.path=./lib","-cp",cp]
                if kind=="cli":
                    cmd+=["cmu.s3d.ltl.app.CLIKt","--_run",file,"--macro","force","--macro-max-binary","0",
                          "--macro-debug",path]
                else:
                    entry=("macro.search.Rq1TinyMain" if kind=="main" else "experiment.ExperimentMain")
                    cmd+=["cmu.s3d.ltl."+entry,"--mode","emit-scope" if kind=="emit" else engine,"--file",file,
                          "--B",str(B),"--b","0","--output",path]
                    if kind=="emit":
                        cmd+=["--variant",engine,"--scope","1"]
                launch(tag,cmd)
                if kind=="emit":
                    expected[tag+"/model.als"]="SAT" if v==1 else "UNSAT"
                    continue
                data=json.loads((path/"result.json").read_bytes())
                status=data.get("solverStatus",data.get("status"))
                vec=data.get("objective")
                if vec is None and status in ("SAT","OPTIMAL"):
                    vec=[data.get("objectiveSecondary")]
                rows[tag]=[status,vec]
                assert (status in ("SAT","OPTIMAL") and vec==[v] if v else status=="UNSAT"),(tag,data)
    (out/"models.txt").write_text("\n".join(expected)+"\n")
    launch("emissions",["java","-cp",jar,kit/"Native.java","models.txt"],out)
    actual=dict(s.split() for s in (out/"emissions.log").read_text().splitlines() if ".als " in s)
    assert actual==expected,(actual,expected)
    for engine in ("macro","tiny","atlas-b","smt"):
        for mode,args,value in [("adaptive",[],[1,3]),("full",[],[1,3]),("fixed",["--b","0"],[0,1]),
                                 ("fixed",["--b","1"],[1,3])]:
            tag="-".join(["improve",engine,mode,*args[1:]])
            result=invoke(kit/"cases/T26.json",out/tag,engine,mode,*args)
            assert result["objective"]==value and result["status"]=="OPTIMAL",tag
            rows[tag]=[result["status"],value]
    save(out/"summary.json",dict(decisions=rows,emitted=actual))
    print(json.dumps(dict(checks=len(rows),emissions=len(actual))))


if __name__=="__main__":
    run(*[Path(p).resolve() for p in sys.argv[1:]])
