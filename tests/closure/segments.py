"""Break isolated BEGIN/APPEND bytes, including valid redundant clauses."""
from release.gates import Circuit,verify_segment
from release import encoding,domain,frontend
from pathlib import Path
import sys,operator

def reject(fn):
    try:fn()
    except (ValueError,TypeError,AttributeError,IndexError):return
    raise AssertionError("fault was accepted")

def check(kit):
    c=Circuit()
    x,y=c.variable("a"),c.variable("b")
    z=c.same(x,y)
    q=c.all((x,-y))
    c.add("required",z)
    b,n=c.cnf(1)
    verify_segment(c,1,b,n)
    bad=[(b.replace(b"2 3\n",b"3 2\n"),n),(b.replace(b"2 3\n",b"2 2\n"),n),
        (b.replace(b"1 0\n",b"-1 0\n"),n),(b+b"1 -1 0\n",n+1),(b+b"-2 0\n",n+1),
        (b[:b.rfind(b"\n",0,-1)+1],n-1),(b.replace(b" 0\n",b"\n",1),n),(b,n-1),
        (b.replace(b"-4",b"4",1),n),(b.replace(b"-5",b"-6",1),n),(b[:-1],n)]
    for body,count in bad:
        assert body!=b or count!=n
        reject(lambda:verify_segment(c,1,body,count))
    start=len(c.defs)
    c.all((z,q))
    b,n=c.cnf(start)
    verify_segment(c,start,b,n)
    for body,count in [(b+b"2 0\n",n+1),(b"2 3\n"+b,n),(b.replace(b"-6",b"6",1),n)]:
        reject(lambda:verify_segment(c,start,body,count))
    for fn in [lambda:c.add("extra",1),lambda:c.variable("extra"),
               lambda:operator.setitem(c.defs,x,("var",())),lambda:operator.setitem(c.inputs,"a",3),
               lambda:c.facts.append(("extra",1)),lambda:setattr(c,"frozen",False)]:
        reject(fn)
    p=frontend.load(kit/"examples/D01.trace")[2]
    pr=encoding.construct(p,domain.allocate(p),p["B"])
    pr.seal()
    reject(lambda:operator.setitem(pr.levels[0],"hi",17))
    reject(lambda:operator.setitem(pr.v["l"],(2,1),1))
    reject(lambda:setattr(pr,"levels",[]))
    for op,args in [("and",(1,3)),("iff",(1,)),("iff",(0,1)),("unknown",(1,2))]:
        c=Circuit()
        c.variable("v")
        c.gate(op,args)
        c.frozen=True
        reject(lambda:verify_segment(c,1,b"2\n1 0\n",1))
    print("BEGIN",len(bad),"APPEND",3,"freeze",9,"invalid definitions",4)

if __name__=="__main__":check(Path(sys.argv[1]))
