from release.backends import Worker
from pathlib import Path
from hashlib import sha256
from time import monotonic_ns
import sys

def sha(x): return sha256(x).hexdigest()


def run(folder):
    folder.mkdir()
    w=Worker(folder/"worker.log")
    w.launch()
    base=b"2\n1 0\n"
    bh=chain=sha(base)
    call=top=0
    expected=["OK","SAT","SAT","UNSAT","SAT","OK","UNSAT","SAT","OK"]
    sequence=[("BEGIN",base),("ASK"," 2"),("ASK"," -2"),("ASK"," 2 -2"),("ASK",""),
              ("APPEND",b"-3 2 0\n3 -2 0\n"),("ASK"," 3 -2"),("ASK"," -3"),("END",b"")]
    try:
        for j,(k,v) in enumerate(sequence,1):
            inc=k in ("BEGIN","APPEND")
            if k=="ASK":
                call+=1
                v=("a"*64+v).encode()
            old=top
            if inc: top=2 if k=="BEGIN" else 3
            h=[k,bh,bh,1,1,j,call if k=="ASK" else 0,bh,chain,old+1 if inc else 0,top,
                (j>1)+1 if inc else 0,sha(v),5000]
            r=w.execute(h,v,monotonic_ns()+5_000_000_000,lambda:None)
            print(h,v,r)
            assert r["status"]==expected[j-1]
            if k=="APPEND": chain=sha((chain+sha(v)).encode())
        w.close(monotonic_ns()+2_000_000_000)
    finally:
        w.close(0,True)
        print(w.log.read_text())


if __name__=="__main__": run(Path(sys.argv[1]))
