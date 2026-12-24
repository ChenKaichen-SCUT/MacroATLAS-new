"""Run from NEW after the last offline verification. D contains the isolated stages."""
from pathlib import Path
import json,shutil,os,hashlib
evidence=Path('evidence')
evidence.mkdir(exist_ok=False)
d=Path(os.environ['D'])
def copy(src,dest):
    assert src.is_file() and not src.is_symlink()
    f=evidence/dest
    f.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(src,f)
def add(folder,rel):
    for f in folder.rglob('*'):
        if f.is_file() and not f.is_symlink() and '__pycache__' not in f.parts:
            copy(f,Path(rel)/f.relative_to(folder))
plan=json.loads(Path('out/protocol/plan.json').read_bytes())
for k,expected in plan['artifacts'].items():
    f=Path(k)
    assert hashlib.file_digest(f.open('rb'),'sha256').hexdigest()==expected
    copy(f,Path('frozen')/f)
for k in ['probes/front','probes/control','probes/adjusted','probes/runner','probes/launcher','probes/sessions','probes/extra','probes/systems',
          'probes/vm/diagnostic','probes/vm/adjusted','probes/checker-controls','candidate/B','candidate/C-new','candidate/C-unseen','candidate/v1']:
    add(d/k,k)
for k in ['candidate/g3a/cases','candidate/g3b/cases','candidate/g3c/cases']:
    add(d/k,k)
for pattern in ['probes/vm/*.serial','probes/*.java','probes/*.py','probes/*.json','probes/*.csv','probes/*.txt','probes/*.log','history/*.json','history/public-ok',
                'candidate/*.log','candidate/g3*/validate.log','candidate/review.py']:
    for f in d.glob(pattern):copy(f,f.relative_to(d))
for f in ['mavenM','mavenA','build.log','explicit.txt','vm/fetch.log','vm/check.rdump','vm/official.rdump','vm/evaluation.rdump']:
    copy(Path(f),Path('build')/f)
print('private evidence files',sum(1 for x in evidence.rglob('*') if x.is_file()))
