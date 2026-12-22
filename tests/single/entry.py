"""Process boundaries. All option tests stop before allocating a decision directory."""
from pathlib import Path
import inspect,json,os,sys,subprocess
from release import search
from audit5 import certificate


def main(kit,out):
    root=Path.cwd()
    out.mkdir()
    task=kit/"reference/cases/late.json"
    cp=os.pathsep.join([str(root/"target/classes"),(root/"target/runtime-classpath.txt").read_text().strip()])
    java=[["java","-cp",cp,"cmu.s3d.ltl."+z] for z in ("extensions.ExtensionMain","app.CLIKt","experiment.ExperimentMain")]
    py=[sys.executable,"-B",str(root/"scripts/solve_extensions.py")]
    flags="""--semantics --scope-policy --engine --materialization --search --stride --b --reuse
        --stop-rule --first-quotient --sample-quotient --block-width --time-circuit --findAny --expected
        --smt-session --mode --macro --file --filename -f --macro-debug --macro-max-binary --macro-search
        -A -e --timeout -T --sem --find-any --algorithm --policy --config --fixed""".split()
    env=os.environ|dict(PYTHON="never-run",MACROATLAS_GATE_LIMIT="0",MACROATLAS_PORT_BITS="0",
                        MACROATLAS_MATRIX_BYTES="0",MACROATLAS_ENGINE="smt")
    def command(cmd,*args):
        return subprocess.run([*cmd,*args],cwd=out,env=env,capture_output=True,timeout=40,text=True)
    checks=0
    for cmd in [py,java[0]]:
        for key in flags:
            for extra in ([key,"old"],[key+"=old"]):
                r=command(cmd,"--request",task,"--output","old",*extra)
                assert r.returncode==2 and "07f98be" in r.stderr and not (out/"old").exists(),(cmd,key,r)
                checks+=1
    print("selector and alias rejections",checks,flush=True)
    for i,cmd in enumerate([py]+java):
        target=out/f"call{i}"
        bound=task if i%2==0 else task.with_suffix(".trace")
        name=os.path.relpath(bound,out)
        r=command(cmd,"--request="+name,"--output",target.name,"--timeout-ms=30000")
        assert r.returncode==0,r
        proof=certificate.verify(bound,target,timeout_ms=30000,exhaustive=True)
        assert proof["objective"]==[1,2]
        assert command(cmd,"--request",name,"--output",target.name).returncode==2
        assert command(cmd,"--help").returncode==0
        assert command(cmd,"--request",name,"--output","bad","--timeout-ms=0").returncode==2
        assert command(cmd,"--request",name,"--output","bad","--request",name).returncode==2
        assert command(cmd,"--request",name,"--output","bad","--engine=macro").returncode==2
        print("forward",i,bound.name,proof)
    for key in ("engine","semantics","limits","b","hidden","scopePolicy","options"):
        raw=json.loads(task.read_bytes())|{key:"l4","trace":str(task.with_suffix(".trace"))}
        test=out/(key+".json")
        test.write_text(json.dumps(raw))
        r=command(py,"--request",test,"--output",key)
        z=json.loads((out/key/"result.json").read_bytes())
        assert r.returncode==1 and z["status"]=="INVALID_INPUT" and not z["actualCalls"] and z["timeoutMs"]==120000
        assert "07f98be" in z["diagnostic"]
    assert list(inspect.signature(search.solve).parameters)==["request","output","timeout_ms"]
    for kw in [dict(engine="smt"),dict(options={}),dict(timeout_ms={}),dict(worker=None),dict(timeout_ms=True)]:
        try: search.solve(task,out/"bypass",**kw)
        except (ValueError,TypeError):pass
        else:raise AssertionError(kw)
    assert not (out/"bypass").exists()
    print("JSON, deadlines, duplicate flags, direct API, external cwd, immutable limits")


if __name__=="__main__": main(*map(Path,sys.argv[1:]))
