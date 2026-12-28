"""One ephemeral chroot, one cgroup and one monotonic process window per dispatch."""
from pathlib import Path
import os,subprocess as sp,sys,ctypes,uuid,json,hashlib,tarfile,shutil,selectors,socket,time,signal,struct,threading
now=time.monotonic_ns
limit=180000000000
root=Path('/rq'); evidence=Path('/ledger'); scratch=Path('/scratch')
cg=Path('/sys/fs/cgroup'); uid=1200
libc=ctypes.CDLL(None,use_errno=True)
sys.path.insert(0,str(root/'concrete'))
from source import parse,formula
def sha(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def read(p): return json.loads(p.read_bytes())
def sync_dir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
def durable(p,data,unique=False):
    dst=p if unique else p.with_name('.'+p.name+'.'+uuid.uuid4().hex)
    with dst.open('xb') as f:
        f.write((json.dumps(data,sort_keys=True,separators=(',',':'))+'\n').encode())
        f.flush(); os.fsync(f.fileno())
    if not unique: dst.replace(p)
    sync_dir(p.parent)
def bind(src,dst,writable=False):
    src=Path(src)
    if src.is_dir(): dst.mkdir(parents=True,exist_ok=True)
    else: dst.parent.mkdir(parents=True,exist_ok=True); dst.touch()
    sp.run(['mount','-n','--bind',str(src),str(dst)],check=True)
    if not writable: sp.run(['mount','-n','-o','remount,bind,ro',str(dst)],check=True)
def layout(job,tool,view,claim=None):
    data=job/'data'; jail=job/'jail'; data.mkdir(); jail.mkdir()
    out=data/'out'; out.mkdir(); os.chown(out,uid,uid)
    tmp=jail/'tmp'; tmp.mkdir(); tmp.chmod(0o1777)
    for d in ['usr','etc']: bind('/'+d,jail/d)
    for d in ['lib','lib64','bin','sbin']: (jail/d).symlink_to('usr/'+d)
    for dev in ['null','urandom','random','zero','full']: bind('/dev/'+dev,jail/'dev'/dev,True)
    (jail/'dev/shm').mkdir(); (jail/'dev/shm').chmod(0o1777)
    for d in ['proc','sys']: bind('/'+d,jail/d)
    bind(out,jail/'out',True)
    if tool!='Z':
        bind('/study/'+tool,jail/'study'/tool)
    if tool in ('S','F','Z','A'):
        addon='observe' if tool=='A' else tool.lower()
        bind('/opt/'+addon,jail/'opt'/addon)
    if tool=='Z':
        bind(root/'oracle',jail/'oracle')
        bind(claim,jail/'input/claim.json')
    if tool=='S': bind(root/'driver/sketch',jail/'observer')
    if tool=='F': bind(root/'driver/flie.py',jail/'observer/flie.py')
    bind(view,jail/'input'/view.name)
    group=cg/job.name; group.mkdir()
    return data,jail,group

def clean(jail,group):
    if group.exists(): group.rmdir()
    sp.run(['umount','-n','-R',str(jail)],check=True) if os.path.ismount(jail) else None
    attached=[r.split()[4] for r in Path('/proc/self/mountinfo').read_text().splitlines() if r.split()[4].startswith(str(jail)+'/')]
    for m in sorted(attached,key=len,reverse=True): sp.run(['umount','-n',m],check=True)
    assert not any(r.split()[4].startswith(str(jail)+'/') for r in Path('/proc/self/mountinfo').read_text().splitlines())
    shutil.rmtree(jail)

def setup(jail,group,cwd):
    (group/'cgroup.procs').write_text('0')
    Path('/proc/self/oom_score_adj').write_text('0')
    os.chroot(jail); os.chdir(cwd)
    os.setgroups([]); os.setgid(uid); os.setuid(uid)

def config(tool,meta):
    env=dict(PATH='/usr/bin:/bin',HOME='/tmp',LC_ALL='C.UTF-8',TZ='UTC',PYTHONDONTWRITEBYTECODE='1',CAPTURE='/out')
    cwd='/study/'+tool
    if tool=='M':
        argv=['python3','-B','scripts/solve_extensions.py','--request','/input/original.trace','--timeout-ms','180000','--output','/out/native']
    if tool=='A':
        env['JAVA_TOOL_OPTIONS']='-javaagent:/opt/observe/observe.jar'
        argv=['java','-Djava.library.path=./lib','-cp','bin/Atlas.jar','cmu.s3d.ltl.app.CLIKt','-f','/input/original.trace','-s','OpenWBOWeighted','-T','180']
    if tool=='F':
        env['LD_LIBRARY_PATH']='/opt/f/lib'
        argv=['/opt/f/bin/python3','-B','/observer/flie.py','/input/flie.trace']
    if tool=='S':
        env.update(PYTHONPATH='/observer:/study/S',PATH='/opt/s/bin:/usr/bin:/bin')
        argv=['python3','main.py','-i','/input/sketch.trace','-s',meta['sketch']]
    if tool=='Z':
        argv=['/opt/z/bin/python','-B','/oracle/judge.py']; cwd='/oracle'
    return cwd,env,argv
def group_empty(group):
    return 'populated 0' in (group/'cgroup.events').read_text()
def kill(group):
    (group/'cgroup.kill').write_text('1')
def reap(group):
    if not group_empty(group): kill(group)
    exits=[]
    while True:
        try: who,status=os.waitpid(-1,0)
        except ChildProcessError: break
        exits.append([who,os.waitstatus_to_exitcode(status),now()])
    while not group_empty(group): time.sleep(.002)
    return exits

class Notice:
    def __init__(self,out):
        self.out=out; self.fd=libc.inotify_init1(os.O_NONBLOCK|os.O_CLOEXEC)
        if self.fd<0: raise OSError(ctypes.get_errno(),'inotify')
        self.add(out); self.times={}
    def add(self,path):
        if libc.inotify_add_watch(self.fd,os.fsencode(path),0x8|0x80|0x100)<0: raise OSError(ctypes.get_errno(),'watch')
    def collect(self):
        while True:
            try: data=os.read(self.fd,65536)
            except BlockingIOError: break
            pos=0
            while pos<len(data):
                _,mask,_,n=struct.unpack_from('iIII',data,pos); pos+=16
                name=data[pos:pos+n].split(b'\0')[0].decode(errors='replace'); pos+=n
                if name=='native' and mask&0x40000000: self.add(self.out/'native')
                if mask&(0x8|0x80) and name in ('end.json','graph.tsv','tree.json','returned.json','answer.json','result.json'):
                    self.times.setdefault(name,now())

def measure(job,d,slot,tool,view,meta,claim=None,dependencies_only=None):
    data,jail,group=layout(job,tool,view,claim)
    cwd,env,argv=config(tool,meta)
    if dependencies_only is not None: argv=dependencies_only
    channel=None; fds=(); expected=set(); buf=b''; count=0; hit=None; hit_ns=None
    if tool=='F' and slot['track']=='constrained' and dependencies_only is None:
        expected={formula(x) for x in parse((view.parent/'original.trace').read_bytes())['expected']}
        assert expected
        channel,child=socket.socketpair()
        fds=(child.fileno(),); env['STREAM_FD']=str(child.fileno())
    selector=selectors.DefaultSelector()
    if channel: selector.register(channel,selectors.EVENT_READ,'formula')
    notice=Notice(data/'out'); selector.register(notice.fd,selectors.EVENT_READ,'notify')
    token=uuid.uuid4().hex
    request=dict(token=token,slot=slot,cwd=cwd,argv=argv,environment=env,view_sha256=sha(view),
                 started_utc_ns=time.time_ns(),boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                 tool=tool,internal_seconds=180 if tool in ('A','M') else None)
    durable(d/'STARTED',request,True)
    fired=[]; cancel=threading.Event()
    def watchdog():
        if not cancel.wait(max(0,(deadline-now())/1e9)):
            fired.append(now()); kill(group)
    with (data/'stdout').open('xb') as stdout,(data/'stderr').open('xb') as stderr,(data/'stream').open('xb') as stream:
        real=time.time_ns(); start=now(); deadline=start+limit
        if tool=='Z': env['DEADLINE_NS']=str(deadline)
        process=sp.Popen(argv,stdin=sp.DEVNULL,stdout=stdout,stderr=stderr,env=env,start_new_session=True,
                       pass_fds=fds,preexec_fn=lambda:setup(jail,group,cwd))
        pid=process.pid; pidfd=os.pidfd_open(pid)
        guard=threading.Thread(target=watchdog,daemon=True); guard.start()
        selector.register(pidfd,selectors.EVENT_READ,'pid')
        if channel: child.close()
        dispatch=dict(token=token,pid=pid,argv=argv,start_ns=start,utc_ns=real,deadline_ns=deadline,spawned_ns=now())
        durable(data/'pid.json',dispatch,True)
        durable(d/'pid.json',dispatch,True)
        error=None; exit_ns=None
        try:
            while exit_ns is None and hit_ns is None:
                for key,_ in selector.select():
                    if key.data=='notify': notice.collect()
                    if key.data=='pid':
                        process.wait(); exit_ns=now()
                    if key.data=='formula':
                        block=channel.recv(65536)
                        if not block:
                            selector.unregister(channel); continue
                        buf+=block
                        if buf.endswith(b'\n'):
                            stamp=now(); term=buf.decode().strip()
                            stream.write(str(stamp).encode()+b'\t'+buf); buf=b''; count+=1
                            if formula(term) in expected and stamp<=deadline:
                                hit=dict(prefix=term,index=count,received_ns=stamp,token=token)
                                durable(data/'match.json',hit,True)
                                hit_ns=now()
                                if hit_ns<=deadline: kill(group)
                            elif not fired:
                                try: channel.sendall(b'.')
                                except BrokenPipeError:
                                    if now()<deadline: raise
            if not exit_ns: process.wait(); exit_ns=now()
        except BaseException as e:
            error=repr(e); kill(group); process.wait(); exit_ns=now()
        finally:
            cancel.set(); guard.join()
            selector.close(); notice.collect()
            os.close(pidfd); os.close(notice.fd)
            if channel: channel.close()
    remaining=not group_empty(group)
    reaped=reap(group); cleaned=now()
    memory=(group/'memory.events').read_text()
    end=hit_ns if hit_ns and hit_ns<=deadline else exit_ns
    proof=dict(**dispatch,slot=slot,tool=tool,wall_ns=end-start,end_ns=end,exit_ns=exit_ns,cleanup_ns=cleaned,
          exit_code=process.returncode,watchdog_ns=fired,still_live_at_parent_exit=remaining,orphans=reaped,
          first_output_ns=notice.times,match_persisted_ns=hit_ns,stream_count=count,
          peak_bytes=int((group/'memory.peak').read_text()),memory_events={a:int(b) for a,b in (l.split() for l in memory.splitlines())},
          observer_error=error,view_sha256=request['view_sha256'],boot_id=request['boot_id'])
    durable(data/'receipt.json',proof,True)
    clean(jail,group)
    return proof

def archive(job,d):
    data=job/'data'
    names={str(p.relative_to(data)):sha(p) for p in sorted(data.rglob('*')) if p.is_file()}
    durable(data/'manifest.json',names,True)
    temp=d/'data.tar.zst.part'; final=d/'data.tar.zst'
    with temp.open('xb') as f:
        sp.run(['tar','-I','zstd -5 -T2','-cf','-','-C',str(data),'.'],stdout=f,check=True)
        f.flush(); os.fsync(f.fileno())
    sp.run(['tar','-I','zstd','--compare','-f',str(temp),'-C',str(data)],check=True)
    temp.replace(final); sync_dir(d)
    return dict(file=final.name,bytes=final.stat().st_size,sha256=sha(final),files=len(names),manifest=sha(data/'manifest.json'))

def start():
    if libc.prctl(36,1,0,0,0)!=0: raise OSError(ctypes.get_errno(),'subreaper')
    assert os.cpu_count()==4 and 7800000<int(Path('/proc/meminfo').read_text().split()[1])<8400000
    assert len(Path('/proc/swaps').read_text().splitlines())==1
