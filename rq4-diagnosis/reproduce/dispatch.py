"""Guest PID 1's child. Run exactly one isolated process tree at a time."""
import ctypes,hashlib,os,pathlib,json,subprocess as sp,sys,time,shutil,signal
from pathlib import Path

def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def run(t,d,uid,probe):
    tag=t['tool']
    actual=tag[0]
    infile=Path('/in/job.trace')
    src=Path('/batch')/t['file']
    assert digest(src)==t['sha256']
    shutil.copyfile(src,infile)
    infile.chmod(0o444)
    d.mkdir(mode=0o700)
    os.chown(d,0,uid)
    d.chmod(0o710) # traverse for this run's group alone
    Path('/tmp').rename('/root/tmp-'+str(uid))
    Path('/tmp').mkdir();Path('/tmp').chmod(0o1777)
    # Even knowing the exact path cannot reveal previous tools' answers.
    denied=['/batch/calls.json','/root/dispatch.py']
    for prev in d.parent.iterdir():
        if prev!=d and prev.is_dir():
            denied += [str(prev/x) for x in ['stdout','stderr','receipt.json','out']]
    denied += [str(d/'stdout'),str(d/'stderr')]
    pid=os.fork()
    if pid==0:
        os.setgroups([]);os.setgid(uid);os.setuid(uid)
        ok=all(not os.access(x,os.R_OK) for x in denied) and os.access(infile,os.R_OK)
        os._exit(0 if ok else 1)
    assert os.waitpid(pid,0)[1]==0
    out=d/'out';out.mkdir(mode=0o700);os.chown(out,uid,uid)
    wd={'M':'/M','S':'/SO','A':'/AO','A0':'/A','S0':'/S'}[tag]
    args={'M':['python3','-B','scripts/solve_extensions.py','--request',str(infile),'--timeout-ms','180000','--output',str(out/'native')],
          'A':['java','-Djava.library.path=./lib','-cp','bin/Atlas.jar','cmu.s3d.ltl.app.CLIKt','-f',str(infile),'-s','OpenWBOWeighted','-T','180'],
          'S':['python3','-B','main.py','-i',str(infile),'-s',t.get('sketch',''),'-m','tree']}[actual]
    if probe and actual=='A':args=['/bin/strace','-f','-s','350','-e','trace=execve,openat','-o',str(out/'exec'),*args]
    env=dict(PATH='/env/bin:/java/bin:/bin',LANG='C.UTF-8',HOME=str(out),RQ_OUT=str(out),PYTHONHASHSEED='0')
    with (d/'started.json').open('x') as marker:
        marker.write(json.dumps([uid,t['id'],t['tool'],identity['plan']]))
        marker.flush();os.fsync(marker.fileno())
    started=time.time()
    klog=sp.check_output(['dmesg'])
    with (d/'stdout').open('wb') as so,(d/'stderr').open('wb') as se:
        before=time.monotonic_ns()
        p=sp.Popen(args,env=env,cwd=wd,user=uid,group=uid,extra_groups=[],start_new_session=True,stdin=sp.DEVNULL,stdout=so,stderr=se)
        killed=False
        while True:
            p.poll()
            if p.returncode is not None:
                try:
                    pid,st=os.waitpid(-1,os.WNOHANG)
                    if pid>0:continue
                except ChildProcessError:break
            if time.monotonic_ns()-before>=180000000000:
                killed=True
                for u in Path('/proc').glob('[0-9]*'):
                    try:
                        if u.stat().st_uid==uid:os.kill(int(u.name),signal.SIGKILL)
                    except ProcessLookupError:pass
                    except FileNotFoundError:pass
            time.sleep(.002)
        elapsed=time.monotonic_ns()-before
    after=sp.check_output(['dmesg'])
    (d/'kernel').write_bytes(after[len(klog):] if after.startswith(klog) else after)
    files={str(f.relative_to(d)):digest(f) for f in sorted(d.rglob('*')) if f.is_file()}
    rec=dict(**t,start_ns=before,end_ns=before+elapsed,candidate=identity['candidate'],plan=identity['plan'],uid=uid,cwd=wd,argv=args,env=env,denied_paths=len(denied),started=started,elapsed_ns=elapsed,deadline=killed or elapsed>=180000000000,exit_code=p.returncode,files=files)
    (d/'receipt.json').write_text(json.dumps(rec,sort_keys=True)+'\n')
    infile.unlink()
    print('DONE',t['id'],tag,round(elapsed/1e9,3),p.returncode,rec['deadline'],flush=True)
    os.sync()
    if not probe:
        txt=(d/'stderr').read_text(errors='replace')+(d/'stdout').read_text(errors='replace')
        if any(s in txt for s in ['ModuleNotFoundError','error while loading shared libraries','Could not find or load main class','No such file or directory','UnsatisfiedLinkError','Permission denied']):raise RuntimeError(txt[:500])

os.umask(0o077)
assert ctypes.CDLL(None).prctl(36,1,0,0,0)==0
identity=json.loads(Path('/root/identity.json').read_text())
for filename,h in identity['files'].items():assert digest(Path('/')/filename)==h,filename
shutil.copyfile('/root/identity.json','/runs/identity.json')
plan=json.loads(Path('/batch/calls.json').read_text())
assert not {'r','out','raw','private','diagnosis'}.intersection(p.name for p in Path('/').iterdir())
assert (Path('/sys/class/net').exists() and {p.name for p in Path('/sys/class/net').iterdir()}<={'lo'})
assert os.cpu_count()==4 and 7900000<int(Path('/proc/meminfo').read_text().split()[1])<8400000
assert len(Path('/proc/swaps').read_text().splitlines())==1
for i,t in enumerate(plan['calls']):
    print('START',i,t['id'],t['tool'],flush=True)
    run(t,Path('/runs')/(t['id']+'-'+t['tool']),3000+i,plan['probe'])
print('ALL_DONE',len(plan['calls']),flush=True)
