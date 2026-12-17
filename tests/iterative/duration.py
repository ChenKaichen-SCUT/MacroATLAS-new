"""An impossible positive duration is not a decision."""
from pathlib import Path
import sys
from release import search as s
from audit5.certificate import verify
from audit5.source import Invalid
class Clock:
    def __init__(self,x,y):self.x,self.y=x,y
    def execute(self,*a):
        return dict(status='UNSAT',assignment=[],session='fresh',frames=[0,0],translateNs=self.x,solveNs=self.y)
d=Path(sys.argv[1]);d.mkdir()
f=d/'clock.trace'
f.write_text('1---0---F---[1]------fact {some F no F}')
for k,times in enumerate([(0,121000000000),(121000000000,0),(0,0)]):
    out=d/str(k)
    o=s.config(search='full')
    z=s.solve(f,out,o,worker=Clock(*times))
    try: check=verify(f,out,True,config=o,timeout_ms=120000)['proofLevel']
    except Invalid as ex:check=str(ex)
    print(times,z['status'],check)
    assert (z['status'],check)==(('UNSAT','source-enumerated') if k==2 else
        ('UNSAT','backend duration') if '--old' in sys.argv else ('INVALID_MODEL','incomplete INVALID_MODEL'))
