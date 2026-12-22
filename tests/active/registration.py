"""A03/A12. Compare registration with independent concrete evaluation."""
from audit5 import source,active
from itertools import permutations
import json

goals=[dict(kind="min-size"),dict(kind="max-count",op="F"),dict(kind="min-count",op="F")]
num=0
for ordering in list(permutations(goals,2))+list(permutations(goals,3))+[goals+goals]:
    raw=json.dumps(dict(schema=1,B=2,trace="x",objectives=ordering)).encode()
    for implicit in (True,False):
        p=source.read_bytes(raw,b"1::0---0::0---F---[1]------fact {root in F}")
        o=dict(search="guided",findAny=not implicit,semantics="atlas-release")
        b,caps=source.scope(p,2)
        a=dict(request=2,effective=b,aliases={},types={},signatures={"F":dict(cap=caps["F"])})
        bd=dict(facts=[],conflict=False,low=0,L=1,Uall=1,needEdge=implicit)
        z=source.interpret(p,[["x0",[]],["F",[0]]],1,{},default=implicit)
        proof=active.derive(p,a,bd,o)
        terms=proof["terms"]
        assert [t["priority"] for t in terms]==[x[0] for x in z["components"]],(terms,z)
        assert [t["direction"] for t in terms]==[x[1] for x in z["components"]]
        assert z["objective"]==[2 if x["kind"]=="min-size" else 1 for x in ordering]+[1]*implicit
        assert proof["ranks"]==sorted([t["priority"] for t in terms],reverse=True)
        assert [t["kind"] for t in terms[int(implicit):]]==[x["kind"] for x in ordering[::-1]]
        num+=1
print(num,"ordered multi-objective registrations")
