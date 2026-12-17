"""Run in a new temporary source copy. No edits to any input or checked-out module."""
from pathlib import Path
import os,sys,shutil,subprocess,tempfile
from textwrap import dedent
root=Path(__file__).resolve().parents[2]
prelude="""
from pathlib import Path
import json
from release import search as s
from audit5 import certificate as ck
from audit5.source import Invalid,read_bytes
f=Path('input.trace')
f.write_bytes(b'1---0---F,G---[1]------fact {some F}')
raw=b'{"schema":1,"B":2,"trace":"input.trace"}'
o=s.config(engine='tiny',search='full')
out=Path('proof')
def check(req=f):return ck.verify(req,out,config=o,timeout_ms=120000)
"""
probe=[
('neg','scripts/audit5/source.py','self.neg() if negated else child()','child()',"""
t=f.read_bytes().replace(b'some F',b'true != not false')
assert s.frontend.compile_bytes(raw,t)['facts'][0][3][0]=='!='
try:read_bytes(raw,t)
except Invalid as ex:
    assert 'not' in str(ex)
    print('wrong rejection at not')
else:print('valid operand')
""",'valid operand','wrong rejection at not'),
('direct','scripts/audit5/certificate.py','check((run/"request.json").is_file()==formed,"direct envelope presence")','formed=formed and (run/"request.json").exists()',"""
f.write_bytes(f.read_bytes().replace(b'some F',b'true != !'))
assert s.solve(f,out,o)['status']=='INVALID_INPUT'
assert check()['proofLevel']=='source-rejection'
(out/'request.json').unlink()
try:check()
except Invalid as ex:print(str(ex))
else:print('rejection without envelope')
""",'direct envelope presence','rejection without envelope'),
('ownership','scripts/audit5/certificate.py','external_path(request,run,"request")','pass',"""
assert s.solve(f,out,o)['status']=='OPTIMAL'
try:check(out/'input.trace')
except Invalid as ex:print(str(ex))
else:print('self commissioned')
""",'external request','self commissioned'),
('pool','scripts/audit5/certificate.py','deepcopy(_pool(raw,data,s,mode,implicit))','_pool(raw,data,s,mode,implicit)',"""
assert s.solve(f,out,o)['status']=='OPTIMAL'
check()['histograms'][0].clear()
try:check()
except Invalid as ex:print(str(ex))
else:print('isolated')
""",'isolated','enumeration'),
('clock','scripts/audit5/certificate.py','check(summary["elapsedNs"]>=span+queries[0]["compileNs"]+prior_verify,"round time span")','pass',"""
r=s.solve(f,out,o)
p=out/'events.jsonl'
events=list(map(json.loads,p.read_text().splitlines()))
# Violate just the inner envelope. Keep enough unrelated outer overhead.
r['elapsedNs']+=1000000000
(out/'result.json').write_text(json.dumps(r))
events[-1]['atNs']+=100000000
p.write_text(''.join(json.dumps(x)+'\\n' for x in events))
try:check()
except Invalid as ex:print(str(ex))
else:print('impossible clock')
""",'round time span','impossible clock'),
('frame','method/release/search.py','or (status=="UNSAT" and ids)','',"""
class Fake:
    def execute(self,*a):return dict(status='UNSAT',assignment=[2],translateNs=0,solveNs=0,session='fresh',frames=[0,0])
print(s.solve(f,out,s.config(search='full'),worker=Fake())['status'])
""",'INVALID_MODEL','UNSAT'),
('tag','method/release/search.py','status=err.status if err.status in ("CAPACITY","TIMEOUT","UNKNOWN","BACKEND_ERROR","INVALID_MODEL") else "BACKEND_ERROR"','status=err.status',"""
class Fake:
    def execute(self,*a):raise s.MissingDecision('OPTIMAL','no bit assignment')
print(s.solve(f,out,s.config(search='full'),worker=Fake())['status'])
""",'BACKEND_ERROR','OPTIMAL'),
('options','method/release/search.py','on if sampleQuotient is None else sampleQuotient','sampleQuotient or on',"""
try:s.validate(s.config(sampleQuotient=False))
except s.frontend.Rejected:print('rejected')
else:print('silently enabled')
""",'rejected','silently enabled')]
for tag,file,before,after,code,x,y in probe:
    observed=[]
    for mutate in (False,True):
        with tempfile.TemporaryDirectory() as td:
            copy=Path(td)
            for name in ('method/release','scripts/audit5'):
                shutil.copytree(root/name,copy/name,ignore=shutil.ignore_patterns('__pycache__'))
            if mutate:
                p=copy/file
                body=p.read_text()
                assert body.count(before)==1
                body=body.replace(before,after)
                if tag=='clock':
                    # The placement test independently implies single-round containment.
                    # Revoke both implementations of the same premise in this mutant.
                    guard='check(latest+duration>=end,"round overlap")'
                    assert body.count(guard)==1
                    body=body.replace(guard,'pass')
                p.write_text(body)
            env=dict(os.environ,PYTHONPATH=os.pathsep.join(str(copy/t) for t in ['method','scripts']))
            answer=subprocess.check_output([sys.executable,'-B','-c',prelude+dedent(code)],cwd=copy,env=env,text=True)
            observed.append(answer.strip())
    assert observed==[x,y],(tag,observed)
    print(tag,*observed,sep=' | ')
