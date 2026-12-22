"""Synthetic driver sanity checks. Does not access the dataset or registry."""
import ctypes
import sys
from pathlib import Path
import registered as reg

out=Path(sys.argv[1])
out.mkdir()
assert ctypes.CDLL(None).prctl(36,1,0,0,0)==0
trace=out/"synthetic.trace"
trace.write_text("1,0;1,0::0\n---\n0,1;0,1::1\n---\nG,F,!,U,&,|,->,X\n---\n[2]\n---\nG(x0)\n---\n"
                 "one sig G0 extends G {} { l=x0 }\nfact { root=G0 }\n")
cp=(reg.D/"atlas.cp").read_text().strip()
for col in "MAS":
    d=out/col
    d.mkdir()
    reg.save(d/"dispatch.json",dict(id="synthetic",column=col))
    try: reg.save(d/"dispatch.json",{})
    except FileExistsError: pass
    else: raise AssertionError("duplicate")
    args=reg.arguments(col,trace,d,cp)
    status=reg.timed(args,d)
    print(args,status)
    assert not status["externalTimeout"] and not status["exit"]
    text=(d/"stdout.txt").read_text()
    if col=="S": assert "FORMULA\tG(x0)" in text and "REL\tordering/next" in text and "SIG\tG0" in text
    if col=="A": assert '"G(x0)"' in text
    if col=="M":
        from audit5.certificate import verify
        assert verify(trace,d/"run",timeout_ms=30000,exhaustive=True)["objective"]==[1]
# Force a one-off timeout on a sleeping child tree in this isolated test process.
d=out/"child"
d.mkdir()
reg.WALL=300_000_000
status=reg.timed([sys.executable,"-c","import subprocess; subprocess.run(['sleep','5'])"],d)
print("cleanup",status)
assert status["externalTimeout"] and not reg.alive(status["processGroup"])
