"""Historical setup correction only. A fresh reproduction starts with v2 permissions."""
from shared import *
src=Path('v1')
h=Path('out/protocol')
old=load(src/'protocol/plan.json')
assert fhash(src/'dispatch.py')==old['generator']['dispatch.py']
for key in ('tasks','schedule','samples'):
    assert fhash(src/'protocol'/(key+'.csv'))==fhash(h/(key+'.csv'))
assert fhash('batch/calls.json')==old['calls_hash']
for item in load('probes/calls.json')['calls']:
    d=Path('vm/check/runs')/(item['id']+'-'+item['tool'])
    rr=rawcheck(d)
    assert rr['denied_paths']>=4
v1=src/'vm/official/runs'
prior={p.name:fhash(p/'receipt.json') for p in sorted(v1.iterdir()) if (p/'receipt.json').exists()}
assert len(prior)==12
audit=dict(previous_plan=fhash(src/'protocol/plan.json'),superseded_dispatcher=fhash(src/'dispatch.py'),
    reason='Earlier process streams were readable by another UID given a known path. No evidence of access. Stop the block and supersede it in full.',
    interrupted=1,completed_excluded=prior,scored_v1=0,scored_version='v2',same_task_and_schedule_bytes=True,
    same_call_list_and_deadlines=True,fix='Unique group traverse permission, private umask, new /tmp per invocation, deny-list check with next real UID before every launch.')
save(h/'revision.json',audit)
old['generator']['dispatch.py']=fhash(Path(__file__).parent/'dispatch.py')
old['preflight_hash']=fhash(h/'preflight.json')
save(h/'plan.json',old)
print('revised plan',fhash(h/'plan.json'))
