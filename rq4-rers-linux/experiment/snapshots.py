from study import *
import re
repo=os.environ['LINUX']
top=Path('upstream/snapshots')
other=Path('upstream/linux')
top.mkdir(exist_ok=True);other.mkdir(exist_ok=True)
folder='kernel/trace/rv/monitors/sleep/'
header='include/rv/ltl_monitor.h'
a=load('kit/anchors/linux.json')
rec={};pairs={};atoms=[]
def store(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    if p.exists():assert p.read_bytes()==b
    else:p.write_bytes(b)
def inspect(rev,file,source):
    if rev in rec:return
    gitfiles=git(source,'ls-tree','-r','--name-only',rev,'--',folder,header,file).decode().splitlines()
    desc=rec[rev]={}
    for f in gitfiles:
        p=other/rev/Path(f).name
        b=git(source,'show',rev+':'+f)
        store(p,b)
        desc[f]=dict(blob=git(source,'rev-parse',rev+':'+f).decode().strip(),sha256=sha(p))
        if f==file and source==repo:store(top/(rev+'.ltl'),b)
    assert folder+'sleep.c' in desc and header in desc
    code=(other/rev/'sleep.c').read_text().splitlines()
    func='';hits=set()
    for i,line in enumerate(code,1):
        fn=re.match('static [^ ]+ ([a-z_]+)\\(',line)
        if fn:func=fn[1]
        for how,who,key,val in re.findall(r'ltl_atom_(set|update|pulse)\((\w+), LTL_(\w+), (.+)\);',line):
            hits.add(key)
            atoms.append(dict(revision=rev,line=i,atom=key,handler=func,task_context=who,mode=how,value=val))
    defs=(other/rev/'sleep.ltl').read_text()
    raw=set(re.findall(r'\b[A-Z][A-Z0-9_]*\b',defs))-set(re.findall(r'^(\w+) =',defs,re.M))
    assert raw==hits,(raw-hits,hits-raw)
for d in a:
    c,p=d['commit'],d['parent']
    assert git(repo,'rev-parse',c+'^1').decode().strip()==p
    for rev,h in [(c,d['commit_sha256']),(p,d['parent_sha256'])]:
        inspect(rev,d['file'],repo)
        assert sha(top/(rev+'.ltl'))==h
    diff=git(repo,'diff','--no-renames',p,c,'--',folder,header,d['file'])
    store(other/(d['case']+'.diff'),diff)
    msg=git(repo,'show','--format=%B','-s',c);store(other/(d['case']+'.msg'),msg)
    pairs[d['case']]=dict(old=p,new=c,diff_sha256=hashlib.sha256(diff).hexdigest(),message_sha256=hashlib.sha256(msg).hexdigest(),
       files=git(repo,'diff','--name-only',p,c,'--',folder,header,d['file']).decode().splitlines(),kunit=[folder+'sleep_kunit.c' in rec[u] for u in [p,c]])
nav=load('kit/survey/refs.json')['ln']['commit']
inspect(nav,a[0]['file'],Path(os.environ['U'])/'navigation')
assert folder+'sleep_kunit.c' in rec[nav] and len(list(top.glob('*.ltl')))==6
Path('inventory/sleep.json').write_text(json.dumps(dict(pairs=pairs,trees=rec,navigation_only=nav),indent=2)+'\n')
with open('inventory/atoms.csv','w') as h:
    w=csv.DictWriter(h,atoms[0]);w.writeheader();w.writerows(atoms)
sp.run([sys.executable,'-B','kit/check_linux.py',str(top)],check=True)
sp.run([sys.executable,'-B','kit/tests/source_counts.py'],check=True)
