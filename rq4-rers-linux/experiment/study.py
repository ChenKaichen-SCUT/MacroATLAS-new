"""Study entry point. Data subprocess sees only the allow-listed roots."""
import argparse, os, sys, subprocess as sp, json, hashlib, csv, tarfile, time, shutil
from pathlib import Path
def sha(f):
    with Path(f).open('rb') as h:return hashlib.file_digest(h,'sha256').hexdigest()
def load(f):return json.loads(Path(f).read_bytes())
def git(repo,*args):return sp.check_output(['git','-C',str(repo),*args],env=dict(os.environ,GIT_NO_LAZY_FETCH='1'))
def inventory():
    c=load('protocol/protocol-lock.json')
    assert sha('kit/SHA256SUMS')==c['kit_sha256']
    for f,h in c['contracts'].items():assert sha(f)==h
    for cmd in [['sha256sum','--quiet','-c','SHA256SUMS'],['python3','-B','anchors.py','--check'],['python3','-B','tests/source_counts.py'],['python3','-B','-m','unittest','discover','-s','tests','-v']]:
        sp.run(cmd,cwd='kit',check=True)
    dest=Path('inventory/frame')
    if not dest.exists():sp.run(['python3','-B','kit/anchors.py','--out',str(dest)],check=True)
    for f in dest.iterdir():assert sha(f)==c['anchors'][f.name]
    s=c['read_only']['source_archive'];d=c['read_only']['source_dot']
    u=Path(os.environ['U'])
    def extract(name,meta,rel,f):
        key=meta['commit']+':'+rel
        blob=git(u/name,'rev-parse',key).decode().strip()
        b=git(u/name,'cat-file','blob',key)
        assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==blob
        if f.exists():assert f.read_bytes()==b
        else:f.write_bytes(b)
        return dict(path=rel,blob=blob,sha256=sha(f),bytes=len(b))
    arc=Path('upstream/rers.tar.xz')
    a=extract('smv',s,s['path'],arc)
    assert a['sha256']==s['sha256']
    fs={}
    with tarfile.open(arc) as z:
        for i in z:
            if i.isdir():continue
            assert i.isfile() and i.name.startswith('RERS_LTL/') and '..' not in Path(i.name).parts
            p=Path('upstream')/i.name;p.parent.mkdir(exist_ok=True,parents=True)
            buf=z.extractfile(i).read()
            if p.exists():assert p.read_bytes()==buf
            else:p.write_bytes(buf)
            fs[i.name]=sha(p)
    dots=Path('upstream/dot');dots.mkdir(exist_ok=True)
    dd={}
    for row in csv.DictReader(open('kit/survey/inventory/dot.csv')):
        name=row['component']+'.dot'
        e=extract('dot',d,d['path']+'/'+name,dots/name)
        assert e['blob']==row['blob'] and row['link'].endswith(d['commit']+'/'+e['path'])
        dd[name]=e
    for r in csv.DictReader(open('kit/survey/output/screen.csv')):
        assert fs['RERS_LTL/'+r['component']+'.nusmv']==r['sha256']
    assert len(dd)==33
    Path('inventory/originals.json').write_text(json.dumps(dict(archive=a,smv=fs,dot=dd),indent=2)+'\n')
    print(len(dd),'DOT and',len(fs),'archive files checked')

def isolate(script,*args,dirs=('inventory','source','tasks','sampling','private','public_inputs','prereg'),extras=()):
    # User, mount, PID and network namespaces. No host worktree, home, other drives or previous study.
    cmd=['bwrap','--unshare-all','--new-session','--die-with-parent','--clearenv','--ro-bind','/usr','/usr',
         '--symlink','usr/bin','/bin','--symlink','usr/lib','/lib','--symlink','usr/lib64','/lib64','--dev','/dev','--proc','/proc','--tmpfs','/tmp',
         '--setenv','PATH','/env/bin:/usr/bin','--setenv','PYTHONHASHSEED','0','--setenv','LANG','C.UTF-8','--setenv','HOME','/tmp','--setenv','KIT','/exp/kit',
         '--ro-bind','env','/env','--dir','/exp','--chdir','/exp']
    if script=='parse.sh':cmd+=['--ro-bind','/etc/java-21-openjdk','/etc/java-21-openjdk','--setenv','PATH','/env/bin:/usr/lib/jvm/java-21-openjdk-amd64/bin:/usr/bin']
    for name in ['kit','protocol','experiment','upstream/RERS_LTL','upstream/dot','upstream/snapshots','upstream/linux','upstream/rers.tar.xz',*extras]:
        if Path(name).exists():cmd+=['--ro-bind',name,'/exp/'+name]
    for name in dirs:
        Path(name).mkdir(exist_ok=True)
        cmd+=['--bind',name,'/exp/'+name]
    sp.run(cmd+[('bash' if script.endswith('.sh') else 'python3'),*(() if script.endswith('.sh') else ('-B',)),'experiment/'+script,*args],check=True)
def main():
    p=argparse.ArgumentParser()
    p.add_argument('stage',choices='inventory sources tasks samples preflight freeze dispatch blind summarize replay'.split())
    p.add_argument('--kit',type=Path,required=True);p.add_argument('--work',type=Path,required=True)
    p.add_argument('--offline',action='store_true');p.add_argument('--frozen')
    p.add_argument('--dry-run',action='store_true');p.add_argument('--resume-pending',action='store_true')
    a=p.parse_args()
    assert __debug__ and a.kit.resolve()==(a.work/'kit').resolve()
    os.chdir(a.work)
    Path('inventory').mkdir(exist_ok=True);Path('evidence').mkdir(exist_ok=True)
    begin=time.time_ns();rc=1
    try:
        if a.stage in ['inventory','sources','tasks','samples','preflight','freeze']:
            assert not Path('prereg/committed.json').exists()
        if a.stage=='inventory':inventory()
        elif a.stage=='sources':isolate('sources.sh')
        elif a.stage=='tasks':
            sp.run([sys.executable,'-B','experiment/snapshots.py'],check=True)
            isolate('tasks.sh')
        elif a.stage=='samples':isolate('samples.sh')
        else:
            from control import run
            run(a,isolate)
        rc=0
    finally:
        with open('evidence/commands.jsonl','a') as h:
            print(json.dumps(dict(stage=a.stage,argv=['$WORK' if x==str(a.work) else '$KIT' if x==str(a.kit) else x for x in sys.argv[1:]],started=begin,ended=time.time_ns(),exit=rc)),file=h)
if __name__=='__main__':main()
