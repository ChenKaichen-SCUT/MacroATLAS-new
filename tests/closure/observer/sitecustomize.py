"""External call-stack counter. Never imports a learner module."""
import atexit,json,sys,time
from collections import Counter
from pathlib import Path
counts=Counter()
timings=[]
calls=[]
starts=[]
def profile(frame,event,arg):
    if event not in ("call","return"):return
    code=frame.f_code
    if "/method/release/" not in code.co_filename:return
    name=code.co_qualname
    if name=="verify_segment":
        if event=="call":starts.append(time.monotonic_ns())
        else:timings.append(time.monotonic_ns()-starts.pop())
    if event!="call":return
    if name not in ("construct","verify_segment","Circuit.cnf","Circuit.clauses","Circuit.evaluate",
                   "Run.check_sat","recover","verify","Run.inherit","classify","Run.exchange"):return
    f=frame
    parents=[]
    while f:
        parents.append(f.f_code.co_qualname)
        f=f.f_back
    if name=="Run.exchange":name="wire/"+frame.f_locals["op"]
    counts[name]+=1
    if "Run.check_sat" in parents:counts["hot/"+name]+=1
    if "Run.inherit" in parents:counts["inherit/"+name]+=1
    if name=="verify_segment":
        d=frame.f_locals
        calls.append([d["start"],len(d["c"].defs)-1,d["count"],len(d["payload"])])
def publish():
    sys.setprofile(None)
    dest=Path(sys.argv[sys.argv.index("--output")+1])
    (dest.parent.parent/"profiles"/(dest.name+".json")).write_text(json.dumps(dict(counts=counts,intervals=calls,segmentNs=timings)))
if sys.argv[0].endswith("solve_extensions.py"):
    atexit.register(publish)
    sys.setprofile(profile)
