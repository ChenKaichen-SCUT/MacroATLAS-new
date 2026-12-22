"""T07. Observe real input reads and step calls, excluding vector creation."""
import sys
from itertools import product
from release.encoding import operation
from release.gates import Circuit
from audit5.model import clauses

class Vector(list):
    reads=0
    def __getitem__(self,i):
        self.reads+=1
        return super().__getitem__(i)

def report():
    for j,a,b,y in [(0,"1","0","0"),(0,"0","1","1"),(1,"111","010","111"),
                    (1,"110","010","110"),(1,"1011","0001","0011"),
                    (2,"1111","0100","1100"),(2,"110","001","111")]:
        bits=lambda s:[1 if z=="1" else -1 for z in s]
        assert operation(Circuit(),"Until",bits(a),bits(b),j)==bits(y)
    checked=0
    for h in range(1,6):
        for j in range(h):
            c=Circuit()
            l,r=[[c.variable(f"{p}{i}") for i in range(h)] for p in "lr"]
            shared=operation(c,"Until",l,r,j)
            rhs=operation(c,"Neg",shared,[],j)
            both=operation(c,"Until",shared,rhs,j)
            for xy in product([0,1],repeat=2*h):
                bit=c.evaluate(x for x,v in zip(l+r,xy) if v)
                def direct(i,x,y):
                    for _ in range(h):
                        if y[i]:return True
                        if not x[i]:return False
                        i=i+1 if i+1<h else j
                    return False
                u=[direct(i,xy,xy[h:]) for i in range(h)]
                assert list(map(bit,both))==[direct(i,u,[not z for z in u]) for i in range(h)]
                checked+=h
    assert checked==30340
    print("h","entry","steps","gates","clauses","childReferences","clauseLiterals","depth",sep="\t")
    for h in (1,2,4,8,16,32):
        for j in sorted({0,h//2,h-1}):
            c=Circuit()
            l,r=[Vector(c.variable(f"{p}{i}") for i in range(h)) for p in "lr"]
            start=len(c.defs)
            calls=0
            def observe(frame,event,arg):
                nonlocal calls
                if event=="call" and frame.f_code.co_name=="step" and frame.f_back.f_code is operation.__code__:calls+=1
            sys.setprofile(observe)
            try:operation(c,"Until",l,r,j)
            finally:sys.setprofile(None)
            added=len(c.defs)-start
            rows=list(clauses(c,start))
            depth=[0]*start
            for op,args in c.defs[start:]:
                assert op=="and" and len(args)==2
                depth.append(max(depth[abs(i)] for i in args)+1)
            assert calls==2*h-j-1==l.reads==r.reads and added<=2*calls and len(rows)<=6*calls
            print(h,j,calls,added,len(rows),l.reads+r.reads,sum(map(len,rows)),max(depth),sep="\t")

if __name__=="__main__":report()
