"""Copy only derived evidence and protocol metadata. Run from the private work tree."""
from shared import *
from delivery import validate_frozen
root=Path(__file__).resolve().parents[1]
def publish():
    validate_frozen()
    global root
    src_root=root
    root=Path(sys.argv[1]).resolve()
    assert not root.exists()
    shutil.copytree(src_root,root,ignore=shutil.ignore_patterns('__pycache__'))
    for d in ('inventory','private','public_inputs','protocol','delivery','validation','reports'):
        src=Path('out')/d
        if src.is_dir():
            for f in sorted(src.rglob('*')):
                if not f.is_file():continue
                if f.name in ('pool.json','preflight.json','observer-S.diff','observer-A.diff'):continue
                assert f.suffix in ('.json','.csv','.txt','.trace')
                dst=root/f.relative_to('out')
                dst.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(f,dst)
    for name,paths in [('A',['A/src','AO/src']),('S',['S/algorithm_tree_new.py','SO/algorithm_tree_new.py'])]:
        diff=sp.run(['diff','-ru','--strip-trailing-cr',*paths],capture_output=True)
        assert diff.returncode==1
        (root/'protocol'/('observer-'+name+'.diff')).write_bytes(diff.stdout)
    if Path('vm/official/runs/guest.txt').exists():
        save(root/'protocol/measured_guest.json',dict(system=Path('vm/official/runs/guest.txt').read_text().splitlines()))
    seal(root)
def seal(root):
    files=sorted(f for f in root.rglob('*') if f.is_file() and f.name!='SHA256SUMS' and '__pycache__' not in f.parts)
    for f in files:
        assert f.suffix not in ('.log','.aut','.jar','.img','.deb','.class','.zip','.traces')
        assert not any(t in f.read_bytes() for t in [str(Path.home()).encode()+b'/',b'/mnt/'+b'e/',b'C:'+bytes([92])+b'Users'+bytes([92])])
    (root/'SHA256SUMS').write_text(''.join(fhash(f)+'  '+f.relative_to(root).as_posix()+'\n' for f in files))
    print('Curated',len(files),'files')
if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[2]=='--seal':seal(Path(sys.argv[1]).resolve())
    else:publish()
