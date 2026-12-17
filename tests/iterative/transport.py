"""Transport contract. Fake pipes only. Existing micro model is never submitted here."""
import io,json,sys,shutil
from pathlib import Path
from unittest.mock import patch
from release import search as s
from audit5.certificate import verify
from audit5.source import Invalid
import verify_source_certificate as cli
d,kit=map(Path,sys.argv[1:3]);d.mkdir()
old='--old' in sys.argv
mid='--mid' in sys.argv
f=d/'wrong.trace'
f.write_text('1---0---F,G---[1]------fact {true = !}')
o=s.config(search='full')
def read(f):return json.loads(f.read_bytes())
def downgrade():
    folder=d/'wrong'
    z=s.solve(f,folder,o)
    assert z['status']=='INVALID_INPUT'
    for tag in ['semantics','protocol']:del z[tag]
    (folder/'result.json').write_text(json.dumps(z))
    try:x=cli.verify(f,folder)
    except (KeyError,Invalid) as ex: verdict='rejected'
    else:verdict=x.get('inputRejected')
    print('lost tags',verdict)
    assert verdict==(True if old else 'rejected')
    micro=kit/'R6/evidence/micro'
    path=micro/'Anchor-narrow'
    opt=s.config(search='guided')
    try:
        v=verify(micro/'cases/Anchor.trace',path,config=opt,timeout_ms=120000,replay=lambda path,status:1)
    except Invalid as ex:answer=str(ex)
    else:answer='accepted'
    print('integer replay',answer)
    assert answer==('accepted' if old else 'replay disagreement')
    assert verify(micro/'cases/Anchor.trace',path,config=opt,timeout_ms=120000)['replayed']==0

def pipes():
    class Pipe:
        def __init__(self,text):
            self.stdin=io.StringIO()
            self.stdout=io.StringIO(text)
        def wait(self):return 0
    for i,line in enumerate(['UNSAT 0 0 2\n','SAT 0 0 2 2\n','UNSAT 0 0','UNSAT 0 -1\n','UNSAT 0 0\n','SAT 1 2 3 2\n']):
        client=s.Alloy(d/'never.log')
        client.worker=Pipe(line)
        try:client.execute(f,10**10)
        except s.MissingDecision as ex:out=ex.status
        else:out='accepted'
        print('pipe',repr(line),out)
        rejected=(i<4 and not (old or mid)) or (not old and i in [2,3])
        assert out==('BACKEND_ERROR' if rejected else 'accepted')
        if rejected:assert client.worker is None
        client.close()
    class Interrupted:
        def execute(self,*args):raise KeyboardInterrupt()
    ok=d/'ok.trace';ok.write_text('1---0---F---[1]------fact {some F}')
    target=d/'break'
    try:s.solve(ok,target,o,worker=Interrupted())
    except KeyboardInterrupt:pass
    else:raise AssertionError('interruption swallowed')
    events=[json.loads(row)['event'] for row in (target/'events.jsonl').read_text().splitlines()]
    print('interrupt',events)
    assert events==(['START'] if old or mid else ['START','FAILURE'])
    if not old and not mid:assert read(target/'result.json')['status']=='BACKEND_ERROR'
    class Cleanup:
        def __init__(self,*args):pass
        def execute(self,*args):
            return dict(status='UNSAT',solveNs=0,translateNs=0,assignment=[],session='fresh',frames=[0,0])
        def close(self):raise OSError('transport cleanup failed')
    target=d/'close'
    with patch.object(s,'Alloy',Cleanup):
        try:z=s.solve(ok,target,o)
        except OSError as exc:
            assert old or mid
            print('cleanup',exc,'has result',(target/'result.json').exists())
            assert not (target/'result.json').exists()
        else:
            print('cleanup',z['status'],z['completedCalls'])
            assert z['status']=='BACKEND_ERROR' and z['certificate'] is None and z['completedCalls']==1
            assert read(target/'result.json')==z and 'scopeSequence' not in z
    if not (mid or old):
        class FalseWorker:
            def __bool__(self):return False
            def execute(self,*args):raise s.MissingDecision('UNKNOWN','borrowed')
        with patch.object(s,'Alloy',side_effect=AssertionError('fallback')):
            assert s.solve(ok,d/'borrowed',o,worker=FalseWorker())['status']=='UNKNOWN'
        print('false-valued worker used')
if __name__=='__main__':
    downgrade()
    pipes()
