"""G2. No measurement or solving. Validate the actual staged files and mounts."""
import os,shutil,sys,subprocess as sp
import machine as m
import static
from pathlib import Path
os.chdir(m.root)
assert sys.version_info[:3]==(3,12,3) and sys.flags.dont_write_bytecode
m.start()
f=m.read(m.root/'freeze.json')
sp.run(['sha256sum','-c','--quiet','SHA256SUMS'],check=True)
sp.run(['python3','-B','verify_plan.py'],check=True)
for d in ['driver','audit','variants']:
    for p in Path(d).rglob('*.py'):compile(p.read_bytes(),str(p),'exec')
trees,locations,calls=static.inspect()
assert trees==f['trees']==static.read('variants/whitelist.json') and calls==static.read('proof/calls.json')
assert static.inventory()==static.read('plan/inventory.json')
slots=static.csvs('slots.csv')
assert slots==f['slots'] and len(slots)==len({(x['task_id'],x['arm']) for x in slots})==1869
assert all(x['tool']=='M' and x['timeout_ms']=='180000' for x in slots)
assert all(shutil.which(x) for x in ('tar','zstd','java','python3','mount','umount'))
assert shutil.disk_usage(m.evidence).free>8*1024**3 and shutil.disk_usage(m.scratch).free>10*1024**3
boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip()
record=m.evidence/'session'/boot
assert '2111.998' in Path('/proc/cpuinfo').read_text()
for arm in m.arms:
    slot=next(x for x in slots if x['arm']==arm)
    view=m.root/'inputs'/slot['task_id']/'original.trace'
    j=m.scratch/('mount-'+boot+arm)
    j.mkdir()
    data,jail,group=m.layout(j,arm,view)
    assert m.group_empty(group)
    for mount in ['study/M','input/original.trace']:
        assert os.statvfs(jail/mount).f_flag&os.ST_RDONLY
    assert m.sha(jail/'input/original.trace')==slot['original_sha256']
    assert list((jail/'study').iterdir())==[jail/'study/M'] and list((jail/'input').iterdir())==[jail/'input/original.trace']
    for p,h in trees[arm]['files'].items():
        q=jail/'study/M'/p
        assert m.sha(q)==h and q.stat().st_mode&4
    assert not (jail/'rq').exists() and not (jail/'ledger').exists()
    m.clean(jail,group)
    shutil.rmtree(j)
m.durable(record/'preflight.json',dict(boot=boot,utc_ns=m.time.time_ns(),manifest=m.sha(m.root/'frozen.sha256'),
    slots=len(slots),trees={k:v['digest'] for k,v in trees.items()},config=m.config(),mounted=True,inventory=623,
    tools={x:shutil.which(x) for x in ('tar','zstd','java','python3')},mode=f['mode'],new_learning_calls=0),True)
print('PREFLIGHT_OK',boot,f['mode'],len(slots),flush=True)
if 'rq3=batch' in Path('/proc/cmdline').read_text():assert f['mode']=='frozen'
