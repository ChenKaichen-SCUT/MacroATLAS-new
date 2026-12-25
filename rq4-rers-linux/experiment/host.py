"""An immutable guest image and a distinct persistent write volume per campaign."""
import hashlib,os,re,time,sys,subprocess as sp,selectors,json,signal,shutil,fcntl
from pathlib import Path
def sha(f):
    with Path(f).open('rb') as h:return hashlib.file_digest(h,'sha256').hexdigest()
def read(f):return json.loads(Path(f).read_bytes())
def launch(tag,resume=False):
    assert re.fullmatch('batch|trial[0-9]+',tag)
    vm=Path('vm')
    lock=(vm/(tag+'.lock')).open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    image=vm/(tag+'.img');disk=vm/(tag+'.data')
    plan=read(Path(tag)/'calls.json')
    assert plan['probe']==(tag!='batch') and not (resume and plan['probe'])
    index=sum(1 for _ in vm.glob(tag+'.*.serial'))
    if not resume:
        assert index==0 and not disk.exists()
        with disk.open('xb') as h:h.truncate((4 if plan['probe'] else 64)<<30)
        sp.run(['mkfs.ext4','-q','-F','-m','0',str(disk)],check=True)
    else:assert disk.exists() and index
    serial=vm/(tag+'.'+str(index)+'.serial')
    root=vm/'deps'
    kernel,=(root/'boot').glob('vmlinuz-*-generic')
    cmd=['taskset','-c','0,2,4,6',str(root/'usr/bin/qemu-system-x86_64'),'-nodefaults','-no-reboot','-display','none','-nic','none','-serial','stdio',
         '-L',str(root/'usr/share/qemu'),'-bios',str(root/'usr/share/seabios/bios-256k.bin'),'-m','8192M','-cpu','host','-smp','4','-accel','kvm',
         '-kernel',str(kernel),'-append','console=ttyS0 root=/dev/vda rw rootfstype=ext4 init=/init loglevel=3 panic=1 mitigations=auto rqresume='+str(int(resume)),
         '-drive','file='+str(image)+',if=virtio,format=raw,snapshot=on','-drive','file='+str(disk)+',if=virtio,format=raw']
    env={**os.environ,'LD_LIBRARY_PATH':str(root/'usr/lib/x86_64-linux-gnu')}
    ids=[c['slot'] for c in plan['calls']]
    prior={}
    for old in sorted(vm.glob(tag+'.*.serial')):
        for line in old.read_text(errors='replace').splitlines():
            if line.startswith('START '):prior[line.split()[1]]=True
    togo=[s for s in ids if s not in prior]
    done=0;active=None;closed=False;buf=b''
    with serial.open('xb',buffering=0) as log:
        log.write((json.dumps(dict(command=cmd,time_ns=time.time_ns(),image=sha(image)))+'\n').encode())
        proc=sp.Popen(cmd,env=env,stdout=sp.PIPE,stderr=sp.STDOUT,stdin=sp.DEVNULL,start_new_session=True)
        sel=selectors.DefaultSelector();sel.register(proc.stdout,selectors.EVENT_READ)
        last=time.monotonic()
        try:
            while True:
                if not sel.select(5):
                    if time.monotonic()-last>540:raise TimeoutError('guest serial watchdog')
                    continue
                data=os.read(proc.stdout.fileno(),65536)
                if not data:break
                buf+=data;log.write(data);os.fsync(log.fileno())
                while b'\n' in buf:
                    raw,buf=buf.split(b'\n',1);line=raw.decode(errors='replace').strip()
                    if line.startswith('START '):
                        assert not active and line.split()[1]==togo[done],line
                        active=togo[done];last=time.monotonic()
                    elif line.startswith('DONE '):
                        assert line.split()[1]==active
                        done+=1;active=None;last=time.monotonic()
                        print('Terminals',done,'of',len(togo),flush=True)
                    elif line.startswith('ALL_DONE '):
                        assert line=='ALL_DONE '+str(len(ids))+' '+str(len(prior)) and done==len(togo) and not active
                        closed=True;last=time.monotonic()
            assert proc.wait(timeout=30)==0 and closed
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:proc.wait(25)
                except sp.TimeoutExpired:proc.kill();proc.wait()
    return extract(tag,index)
def extract(tag,index):
    disk=Path('vm')/(tag+'.data')
    dest=Path('raw' if tag=='batch' else 'evidence')/(tag+'-'+str(index))
    dest.mkdir(parents=True,exist_ok=False)
    with (dest/'rdump.log').open('xb') as err:
        sp.run(['debugfs','-R','rdump / '+str(dest),str(disk)],stderr=err,check=True)
    plan=read(Path(tag)/'calls.json');folder=dest/'runs'
    recorded={}
    for f in Path('vm').glob(tag+'.*.serial'):
        for line in f.read_text(errors='replace').splitlines():
            if line.startswith('DONE '):
                _,k,h=line.split();assert k not in recorded;recorded[k]=h
    assert set(recorded)=={c['slot'] for c in plan['calls']}=={p.name for p in folder.iterdir()}
    for c in plan['calls']:
        assert sha(folder/c['slot']/'receipt.json')==recorded[c['slot']]
    print('Receipts',len(recorded),dest,flush=True)
    return dest
if __name__=='__main__':
    assert re.fullmatch('trial[0-9]+',sys.argv[1])
    launch(sys.argv[1])
