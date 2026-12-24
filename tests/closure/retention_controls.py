"""Post-build semantic, tamper and lifecycle controls. Only synthetic subjects."""
from pathlib import Path
import sys,os,signal,json,subprocess as sp,io,time
from unittest.mock import patch,Mock
from tempfile import TemporaryDirectory
from independent import read,rows,raw,external,S,universe
from damage import damage,verify
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"method"))
from release import search,backends
from failures import deadline,HIDDEN

def controls(folder):
    req=lambda name:folder/"requests"/(name+".trace")
    run=lambda name:folder/"runs"/name
    a=read(folder/"audit.json")
    def res(n):return read(run(n)/"result.json")
    def target(n):return read(run(n)/"target.json")
    def kinds(n):
        return [(q["kind"],z[1]) for q,z in zip(a[n]["queries"],a[n]["trace"],strict=True)]
    for n in ["unary","repeat","occupied"]:
        f=target(n)
        assert f["retention"]["upper"]==1<f["upper"][0]
    assert kinds("json")==kinds("cost")==[("CAPPED","SAT")]
    cost=a["cost"]["queries"][0]["layer"]
    assert cost["minimum"]>max(cost["t"],target("cost")["E"])
    assert kinds("newChild")==[("CAPPED","UNSAT"),("REWARD","SAT"),("LEVEL","UNSAT")]
    assert a["newChild"]["queries"][0]["layer"]["equal"]
    assert res("newChild")["gains"]==[1,-2]
    assert a["saturated"]["transfers"] and not a["observed"]["transfers"]
    assert a["needG"]["prefixes"][1]["feasible"]==0<a["needG"]["prefixes"][2]["feasible"]
    assert not target("needG")["retention"]["hereditary"]
    assert ("DELTA","SAT") in kinds("delta")
    assert ("DELTA","UNSAT") in kinds("inheritedTie")
    assert res("inheritedTie")["steps"][-1]["inherited"]
    ties=[g for g in universe(external(req("inheritedTie")))[1] if g[4] and g[2]==a["inheritedTie"]["gains"]]
    assert {g[3] for g in ties}=={1,2}
    for name in ("role","guard","duplicate","optional","mixed","termzero","otherRank","empty"):
        assert not target(name)["retention"]["enabled"]
    assert res("role")["gains"]==[2,-1] and res("duplicate")["gains"]==[2,-1]
    assert res("flipped")["gains"]!=res("visible")["gains"]
    maps={}
    for x,y in [("visible",n) for n in ("renamed","commute","unfold","helper")]+[("orderA","orderB")]:
        assert res(x)["gains"]==res(y)["gains"]
        graph=res(y)["witness"]
        if y=="renamed":
            graph["names"]["H"]=graph["names"].pop("V")
            for label,roles in graph["nodes"]:
                roles[:]=[1-i if i<2 else i for i in roles]
        p=external(req(x))
        z=S.verify_graph(p,p["B"],graph)
        assert z["structural"] and all(z["samples"])
        maps[y]=[x,z["objective"]]
    damaged={n:damage(req(n),run(n)) for n in ("saturated","observed","flipped","newChild")}
    faults={}
    with TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        other=tmp/"arbitrary.trace"
        other.write_bytes(req("visible").read_bytes())
        moved=tmp/"relocated"
        sp.run([sys.executable,"-B",str(ROOT/"scripts/solve_extensions.py"),"--request",str(other),
                "--timeout-ms","60000","--output",str(moved)],check=True)
        verify(other,moved,timeout_ms=60000,exhaustive=True)
        assert read(moved/"result.json")["gains"]==a["visible"]["gains"]
        # Hold the writer inside the actual call to seal, then SIGKILL.
        script="""import sys,os,signal
sys.path.insert(0,sys.argv[1])
from release import search
real=search.save
def die(p,x):
    if p.name=="end.json":os.kill(os.getpid(),signal.SIGKILL)
    real(p,x)
search.save=die
search.solve(sys.argv[2],sys.argv[3],60000)
"""
        partial=tmp/"preseal"
        proc=sp.run([sys.executable,"-B","-c",script,str(ROOT/"method"),str(other),str(partial)])
        assert proc.returncode==-signal.SIGKILL and (partial/"result.json").exists()
        try:verify(other,partial,timeout_ms=60000)
        except FileNotFoundError:faults["preseal"]=proc.returncode
        else:raise AssertionError("missing seal")
        real=backends.Worker.execute
        for tag in ("TIMEOUT","UNKNOWN","empty","partial","double","exit"):
            def inject(self,h,body,deadline,sent):
                if h[0]!="ASK" or tag=="exit":return real(self,h,body,deadline,sent)
                sent()
                if tag in ("TIMEOUT","UNKNOWN"):return dict(status=tag,assignment=[],index=0,workNs=0)
                line={"empty":"","partial":"1 SAT 0","double":"1 UNSAT 0 0\n"*2}[tag]
                return backends.frame(line,"1")
            close=backends.Worker.close
            def finish(self,*args,**kw):
                close(self,*args,**kw)
                if tag=="exit":
                    self.worker=Mock(stdin=io.BytesIO(),stdout=io.BytesIO())
                    self.worker.wait.return_value=7
                    close(self,*args,**kw)
            with patch.object(backends.Worker,"execute",inject),patch.object(backends.Worker,"close",finish):
                r=search.solve(other,tmp/tag,60000)
            assert r["status"]==(tag if tag.isupper() else "BACKEND_ERROR") and all(r[k] is None for k in HIDDEN),r
            try:verify(other,tmp/tag,timeout_ms=60000)
            except S.Invalid as ex:assert str(ex)=="incomplete "+r["status"]
            else:raise AssertionError(tag)
            faults[tag]=r["status"]
        bounds=[deadline(tmp,v) for v in (-1,0,1)]
    return dict(inverse=maps,renamed_path=True,negative_guard=True,ties=len(ties),damage=damaged,faults=faults,deadline=bounds)
if __name__=="__main__":
    folder=Path(sys.argv[1])
    (folder/"controls.json").write_bytes(raw(controls(folder)))
