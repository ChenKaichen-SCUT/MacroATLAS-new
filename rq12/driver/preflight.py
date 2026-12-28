"""Static dependency checks and supervisor I/O. No native learning, no solver invocation."""
from machine import *
start()
import batch
sys.path.insert(0,'/rq/review')
import recompute
for fn in ('native.sha256','dependencies.sha256'):
    sp.run(['sha256sum','--quiet','-c',str(root/'protocol'/fn)],cwd='/',check=True)
for k,cmd in read(root/'protocol/commands.json').items():
    assert config(k,dict(sketch='<plan.sketch>'))[2]==cmd
group=cg/'cleanup_check'
group.mkdir()
def join():
    (group/'cgroup.procs').write_text('0')
process=sp.Popen(['/bin/sh','-c','sleep 60 & wait'],preexec_fn=join)
for _ in range(100):
    if len((group/'cgroup.procs').read_text().splitlines())==2: break
    time.sleep(.005)
assert len((group/'cgroup.procs').read_text().splitlines())==2
kill(group)
assert process.wait()==-9
reap(group)
assert group_empty(group)
group.rmdir()
print('Native file hashes, command bindings and process-tree cleanup OK')
work=evidence/'preflight'/uuid.uuid4().hex; work.mkdir()
print('preflight',work,flush=True)
checks={
'M':['python3','-B','-c',"import os;assert os.access('scripts/solve_extensions.py',os.R_OK) and os.access('target/classes/ReleaseSolver.class',os.R_OK);print('M files readable')"],
'A':['java','-version'],
'F':['/opt/f/bin/python3','-B','-c',"from solverRuns import run_solver; import inspect,z3; print(inspect.signature(run_solver),z3.get_version())"],
'S':['python3','-B','-c',"import main,z3;print(main.check_existence_tree.__name__,z3.get_version())"],
'Z':['/opt/z/bin/python','-B','-c',"import reader,encode,z3;print(z3.get_version_string())"]}
for k,argv in checks.items():
    job=scratch/('dep'+uuid.uuid4().hex); job.mkdir()
    d=work/k; d.mkdir()
    v=root/'protocol/conversion.json'
    p=measure(job,d,dict(track='dependencies'),k,v,dict(sketch=''),v if k=='Z' else None,argv)
    for file in ['stdout','stderr']: print(k,file,(job/'data'/file).read_text()[:1200],flush=True)
    assert p['exit_code']==0 and p['observer_error'] is None
    assert 'Error in sitecustomize' not in (job/'data/stderr').read_text()
    a=archive(job,d); durable(d/'audit.json',a)
    shutil.rmtree(job)
print('Static environment checks OK')
