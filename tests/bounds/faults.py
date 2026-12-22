"""Faults at the actual frame and lifetime boundaries. All sources synthetic."""
from pathlib import Path
from unittest.mock import patch
import sys
from release import backends,search
from audit5 import source,certificate
from criteria import rejects


def main(out):
    out.mkdir()
    request=out/"test.trace"
    request.write_text("1---0---F,G---[2]------fact {root in G} soft fact {some F}")
    method=backends.Worker.execute
    closed=backends.Worker.close
    def run(name,expected):
        hits=[]
        def inject(self,h,body,deadline,sent):
            if name=="load" and h[0]=="BEGIN":
                hits.append(name)
                sent()
                raise backends.MissingDecision("BACKEND_ERROR","load interrupted")
            r=method(self,h,body,deadline,sent)
            if h[0]!="ASK" or hits or name=="exit": return r
            hits.append(name)
            if name in ("timeout","unknown"): r.update(status=name.upper(),assignment=[])
            if name=="repeat": r["assignment"].append(r["assignment"][0])
            if name=="partial": r["assignment"].pop()
            if name in ("truncated","sequence","tail","negative"):
                line=dict(truncated="1 SAT 0",sequence="2 SAT 1 0 2\n",tail="1 SAT 1 0 2\nx",
                          negative="1 UNSAT 1 0 2\n")[name]
                return backends.frame(line,"1")
            return r
        def close(self,*args,**kw):
            if name=="exit" and self.worker is not None:
                hits.append(name)
                self.worker.kill()
            return closed(self,*args,**kw)
        with patch.object(backends.Worker,"execute",inject),patch.object(backends.Worker,"close",close):
            r=search.solve(request,out/name,30000)
        assert hits==[name],hits
        assert expected==r["status"],(name,r)
        assert all(r[k] is None for k in ("witness","certificate","directions","objective","proofLevel","domain","gains","proofNs"))
        rejects(lambda:certificate.verify(request,out/name,timeout_ms=30000))
        counts=[r[z] for z in search.CALLS]
        assert counts==sorted(counts,reverse=True)
        if name=="load": assert not any(counts)
        if name in ("partial","repeat","timeout","unknown"): assert counts==[1,1,0,0]
        if name in ("truncated","sequence","tail","negative"): assert counts==[1,0,0,0]
        print(name,r["status"],r["failedStage"],counts)
    for tag in ("timeout","unknown","partial","repeat","load","exit","negative","tail","sequence","truncated"):
        run(tag,tag.upper() if tag in ("timeout","unknown") else
            "CHECK_FAILED" if tag in ("repeat","partial") else "BACKEND_ERROR")


if __name__=="__main__": main(Path(sys.argv[1]))
