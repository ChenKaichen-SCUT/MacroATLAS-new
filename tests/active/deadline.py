"""A decision at exactly the timeout is not admissible, even without backend calls."""
from pathlib import Path
from unittest.mock import patch
from batch import options
from release import search
from audit5.certificate import verify
from audit5.source import Invalid
import sys


def check(root):
    request=root/"micro/inputs/static.json"
    for elapsed in (999999,1000000,1000001):
        d=root/("commit-"+str(elapsed))
        with patch.object(search.time,"monotonic_ns",side_effect=[0,elapsed,elapsed]), \
             patch.object(search.time,"monotonic",return_value=.000999999):
            r=search.solve(request,d,options(),1)
        assert r["elapsedNs"]==elapsed and not r["actualCalls"]
        if elapsed<1000000:
            assert verify(request,d,True,config=options(),timeout_ms=1)["status"]=="UNSAT"
        else:
            try:verify(request,d,True,config=options(),timeout_ms=1)
            except Invalid as e:assert str(e)=="incomplete TIMEOUT"
            else:raise AssertionError
            assert r["status"]=="TIMEOUT" and r["certificate"] is None
        print(elapsed,r["status"])


if __name__=="__main__":check(Path(sys.argv[1]))
