"""Large input descriptions, tiny physical layouts. No large source enumeration."""
from pathlib import Path
from unittest.mock import patch
import sys
from batch import options,save
from audit5 import active
from audit5.certificate import verify
from audit5.model import read,same
from audit5.source import Invalid
from release import domain,search


def run(root):
    root.mkdir()
    def small(*args):
        r=range(*args)
        assert len(r)<4096
        return r
    assert active.folder(10**128,1)=="scope-large-1"
    assert active.wire(2**16384)=="0x1"+"0"*4096
    try:same(active.wire(2**16384),active.wire(2**16384+1),"large multiplier")
    except Invalid as e:print("rejected",e)
    else:raise AssertionError
    for name,tail,params,value in [
        ("path","F---844------fact {root in F}",{},[1]),
        ("large","F,G---4096------fact {root in F no G (all a,b,c,d:G | softno[2] F)}",{},[0,1]),
        ("empty","prop---[4096]---x0---fact {root=x0}",dict(findAny=True,expected=True),[])]:
        request=root/(name+".trace")
        request.write_text("1::0---0::0---"+tail)
        o=options(**params)
        dest=root/name
        with patch.object(domain,"range",small,create=True):
            result=search.solve(request,dest,o)
        assert result["objective"]==value,result.get("diagnostic")
        assert result["m"]==int(name!="empty")
        report=verify(request,dest,False,config=o,timeout_ms=120000)
        if name=="large":
            d=read(dest/"scope-large-1/target.json")
            assert int(d["terms"][0]["instances"],16)==2**16384
        if name=="empty":assert result["expectation"]["status"]=="HIT"
        save(root/(name+".audit.json"),dict(config=o,report=report))
        print(name,result["B"].bit_length(),value,report["calls"])


if __name__=="__main__":run(Path(sys.argv[1]))
