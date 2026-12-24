from shared import *
from delivery import validate_frozen

def digest_tree(path):
    p=Path(path)
    files={str(f.relative_to(p)):fhash(f) for f in sorted(p.rglob('*')) if f.is_file()}
    return dict(tree_digest=hashof(files),files=len(files),bytes=sum((p/x).stat().st_size for x in files))
def chain():
    validate_frozen()
    dst=Path('out/protocol')
    for f in ['observer-A.diff','observer-S.diff']:shutil.copyfile(f,dst/f)
    deps={p.name:fhash(p) for p in sorted(Path('vm').glob('*.deb'))}
    jars={}
    for a in ('M','A','AO'):
        jars[a]={Path(p).name:fhash(p) for p in Path(a+'/target/runtime-classpath.txt').read_text().strip().split(':') if p}
    base=Path('vm/stage-batch')
    paths=[p for p in sorted(base.iterdir()) if p.is_dir() and p.name not in ('root','batch')]
    trees={p.name:digest_tree(p) for p in paths}
    artefacts={str(f.relative_to(base)):fhash(f) for f in sorted(base.rglob('*')) if f.is_file() and (
        f.suffix in ('.class','.jar') or f.name in ['open-wbo','java','python3','libjvm.so','libz3.so'] or
        (f.name.find('.so')!=-1 and '/env/' not in str(f)) or f.suffix=='.py' and f.relative_to(base).parts[0] in ('M','SO'))}
    bundle=(Path(__file__).resolve().parents[1]/'protocol')
    plan=load(dst/'plan.json')
    cfg=load(bundle/'protocol.json')
    assert cfg['pinned']['M']['rev']==plan['candidate']==load(dst/'batch-guest.json')['candidate']
    assert load(dst/'export.json')['commits']['M']==plan['candidate']
    assert all('BUILD SUCCESS' in Path(f).read_text() for f in ['mavenM','mavenA','build.log'])
    conda=[]
    for f in sorted(Path('env/conda-meta').glob('*.json')):
        x=load(f);conda.append({k:x.get(k) for k in ('name','version','build','sha256','url')})
        assert not x.get('url') or x['url'].startswith('https://conda.anaconda.org/conda-forge/')
    save(dst/'conda.json',conda)
    pip=sp.check_output(['env/bin/python','-m','pip','freeze'],text=True)
    (dst/'pip.txt').write_text(''.join(l+'\n' for l in pip.splitlines() if '==' in l and l.lower().split('==')[0] not in {v['name'].lower() for v in conda}))
    save(dst/'fingerprint.json',dict(
        commits={a:q['rev'] for a,q in cfg['pinned'].items() if q['run']},plan_hash=fhash(dst/'plan.json'),
        host=sp.check_output(['uname','-srmo'],text=True).strip(),
        cpu=next(l for l in Path('/proc/cpuinfo').read_text().splitlines() if 'model name' in l),
        qemu_version=sp.check_output(['bash','-c','LD_LIBRARY_PATH=vm/deps/usr/lib/x86_64-linux-gnu vm/deps/usr/bin/qemu-system-x86_64 --version'],text=True).splitlines()[0],
        attached='4 vCPU / 8192 MiB / no swap / private ext4 / no NIC / sequential',
        preflight_guest=Path('vm/check/runs/guest.txt').read_text().splitlines(),
        python=sys.version,spot=spot.version(),java=sp.check_output(['java','-version'],stderr=sp.STDOUT,text=True).splitlines()[0],
        maven=sp.check_output(['mvn','-v'],text=True).splitlines()[0].split(' (')[0],
        packages=deps,build_jars=jars,guest_trees=trees,guest_artifacts=artefacts,
        kernel=fhash(next(Path('vm/deps/boot').glob('vmlinuz-*'))),
        qemu=fhash('vm/deps/usr/bin/qemu-system-x86_64'),
        jar_A=fhash('A/bin/Atlas.jar'),jar_AO=fhash('AO/bin/Atlas.jar'),
        JVM_M=['-Xms512m','-Xmx3g','-Xss16m'],JVM_A=['-Xms512m','-Xmx4g'],
        preflight_sha256=plan['preflight_hash'],scope_policy_A='native first feasible',scope_policy_M='atlas-release / final scope'))
    # Retain structured observations and content hashes only. The original
    # tracer output and per-process streams remain outside version control.
    pf=load(dst/'preflight.json')
    for x in pf['backend']:
        lines=x.pop('evidence');x['extraction_sha256']=hashof(lines)
        x['weighted_cli']=any('--_run' in s and 'OpenWBOWeighted' in s for s in lines)
        x['wcnf_exec']=sum('open-wbo' in s and '.wcnf' in s for s in lines)
        x['atlas_jar_opens']=sum('openat(' in s and 'Atlas.jar' in s for s in lines)
        assert x['weighted_cli'] and x['wcnf_exec'] and x['atlas_jar_opens']
    save(dst/'preflight_summary.json',pf)
    print('Provenance',len(artefacts),len(conda))
if __name__=='__main__':chain()
