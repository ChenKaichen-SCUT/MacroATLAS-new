"""The only location in the isolated VM that can start a measured learner."""
import ctypes,hashlib,os,json,subprocess as sp,time,shutil,signal,resource
from pathlib import Path
base=Path('/runs')
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def syncdir(p):
    fd=os.open(p,os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def exclusive(file,doc):
    with file.open('x') as h:
        print(json.dumps(doc,sort_keys=True),file=h);h.flush();os.fsync(h.fileno())
    syncdir(file.parent)
def isolate(uid,d,wd):
    denied=['/batch/calls.json','/root/guest.py','/root/build.json','/kit','/M/scripts/verify_source_certificate.py','/private','/raw']
    for other in base.iterdir():
        if other!=d and other.is_dir():
            denied.extend(str(other/f) for f in ('stdout','stderr','out','receipt.json'))
    denied+=[str(d/x) for x in ('started.json','input.trace')]
    pid=os.fork()
    if pid==0:
        os.setgroups([]);os.setgid(uid);os.setuid(uid)
        ok=all(not os.access(p,os.R_OK) for p in denied) and os.access('/in/job.trace',os.R_OK)
        ok=ok and not os.access('/in/job.trace',os.W_OK) and not os.access('/in',os.W_OK) and os.access('/out',os.W_OK)
        ok=ok and os.access(wd,os.X_OK) and not os.access('/runs',os.R_OK)
        os._exit(0 if ok else 1)
    assert os.waitpid(pid,0)[1]==0
    return len(denied)
def footprint(uid,procs,kill):
    rss=0
    for path in Path('/proc').glob('[0-9]*'):
        try:
            if path.stat().st_uid!=uid:continue
            pid=int(path.name)
            if kill:os.kill(pid,signal.SIGKILL);continue
            info=(path/'statm').read_text().split()
            if len(info)>1:rss+=int(info[1])*4
            cmd=(path/'cmdline').read_bytes().decode(errors='replace').strip('\0').split('\0')
            if cmd[0]:procs[path.name]=cmd
        except (OSError,ValueError):pass
    return rss
def run(t,d,uid,probe):
    tool=t['tool'];a=tool[0]
    wd={'A':'/AO','A0':'/A','M':'/M','S':'/SO','S0':'/S'}[tool]
    infile=Path('/in/job.trace')
    src=Path('/batch')/t['file']
    assert digest(src)==t['trace'] and Path(wd).exists()
    if a=='S':
        b=json.dumps([t['trace'],t['sketch']],separators=(',',':')).encode()
        assert hashlib.sha256(b).hexdigest()==t['input_sha']
    else:assert t['trace']==t['input_sha']
    shutil.copyfile(src,infile);infile.chmod(0o444)
    d.mkdir(mode=0o700);os.chown(d,0,uid);d.chmod(0o710);syncdir(d.parent)
    shutil.copyfile(src,d/'input.trace')
    o=d/'out';o.mkdir(mode=0o700);os.chown(o,uid,uid)
    Path('/out').symlink_to(o)
    argv={'M':['python3','-B','scripts/solve_extensions.py','--request','/in/job.trace','--timeout-ms','180000','--output','/out/native'],
          'A':['java','-Djava.library.path=./lib','-cp','bin/Atlas.jar','cmu.s3d.ltl.app.CLIKt','-f','/in/job.trace','-s','OpenWBOWeighted','-T','180'],
          'S':['python3','-B','main.py','-i','/in/job.trace','-s',t.get('sketch',''),'-m','tree']}[a]
    if probe and a=='A':argv=['/bin/strace','-f','-s','350','-e','trace=execve,openat','-o','/out/exec',*argv]
    env=dict(PATH='/env/bin:/java/bin:/bin',LANG='C.UTF-8',HOME='/out',RQ_OUT='/out',PYTHONHASHSEED='0')
    denied=isolate(uid,d,wd)
    kernel=sp.check_output(['dmesg'])
    procs={};peak=0;next_seen=0;killed=False;kill_at=None
    with (d/'stdout').open('xb') as so,(d/'stderr').open('xb') as se:
        exclusive(d/'started.json',dict(slot=t['slot'],uid=uid,plan=plan['digest'],bundle=identity,arrival_ns=time.monotonic_ns()))
        print('START',t['slot'],flush=True)
        u=resource.getrusage(resource.RUSAGE_CHILDREN)
        wall=time.time_ns();before=time.monotonic_ns()
        proc=sp.Popen(argv,env=env,cwd=wd,user=uid,group=uid,extra_groups=[],start_new_session=True,
                      stdin=sp.DEVNULL,stdout=so,stderr=se)
        while True:
            if proc.poll() is not None:
                try:
                    pid,status=os.waitpid(-1,os.WNOHANG)
                    if pid>0:continue
                except ChildProcessError:break
            now=time.monotonic_ns()
            if now-before>=180000000000:
                if not killed:kill_at=now;killed=True
                footprint(uid,procs,True)
            elif now>=next_seen:
                peak=max(peak,footprint(uid,procs,False));next_seen=now+100000000
            time.sleep(.002)
        so.flush();se.flush()
    end=time.monotonic_ns();elapsed=end-before
    v=resource.getrusage(resource.RUSAGE_CHILDREN)
    after=sp.check_output(['dmesg']);(d/'kernel').write_bytes(after[len(kernel):] if after.startswith(kernel) else after)
    files={str(f.relative_to(d)):digest(f) for f in sorted(d.rglob('*')) if f.is_file()}
    assert files['input.trace']==t['trace']
    rec=dict(**t,uid=uid,cwd=wd,argv=argv,env=env,processes=procs,peak_tree_rss_kib=peak,denied=denied,plan=plan['digest'],bundle=identity,
              wall_epoch_ns=wall,start_ns=before,end_ns=end,elapsed_ns=elapsed,deadline=elapsed>=180000000000,kill_at=kill_at,
              cleanup_ns=end-kill_at if kill_at else 0,cpu_s=v.ru_utime+v.ru_stime-u.ru_utime-u.ru_stime,
              exit_code=proc.returncode,files=files)
    exclusive(d/'receipt.json',rec);os.sync()
    print('DONE',t['slot'],digest(d/'receipt.json'),flush=True)
    infile.unlink();Path('/out').unlink()
    temp=Path('/root')/('temp-'+str(uid))
    Path('/tmp').rename(temp);Path('/tmp').mkdir();Path('/tmp').chmod(0o1777)
    shutil.rmtree(temp)
    if not probe:
        text=(d/'stderr').read_text(errors='replace')+(d/'stdout').read_text(errors='replace')
        assert not any(x in text for x in ['ModuleNotFoundError','error while loading shared libraries','Could not find or load main class','UnsatisfiedLinkError','Permission denied'])
def main():
    global identity,plan
    os.umask(0o077)
    assert ctypes.CDLL(None).prctl(36,1,0,0,0)==0
    meta=Path('/root/build.json')
    identity=digest(meta)
    for k,v in json.loads(meta.read_bytes()).items():assert digest(Path('/')/k)==v,k
    plan=json.loads(Path('/batch/calls.json').read_bytes())
    assert not {'kit','source','upstream','public_inputs','private','review','audit','blind','experiment'}.intersection(x.name for x in Path('/').iterdir())
    assert {p.name for p in Path('/sys/class/net').iterdir()}<={'lo'}
    assert os.cpu_count()==4 and 7900000<int(Path('/proc/meminfo').read_text().split()[1])<8400000
    assert len(Path('/proc/swaps').read_text().splitlines())==1
    resume='rqresume=1' in Path('/proc/cmdline').read_text()
    base.chmod(0o711)
    print('BOOT',identity,plan['digest'],len(plan['calls']),flush=True)
    skip=0
    for i,t in enumerate(plan['calls']):
        d=base/t['slot']
        if d.exists():
            assert resume and (d/'started.json').exists()
            prior=json.loads((d/'started.json').read_bytes())
            assert prior['plan']==plan['digest'] and prior['bundle']==identity and prior['uid']==3000+i
            skip+=1;continue
        assert shutil.disk_usage(base).free>2*1024**3
        run(t,d,3000+i,plan['probe'])
    print('ALL_DONE',len(plan['calls']),skip,flush=True)
main()
