from pathlib import Path
import subprocess as sp, tarfile, json,io,hashlib
sources=json.loads(Path('kit/plan/sources.json').read_text())
for k,repo,inc in [
('a','../round5-evidence/atlas',['benchmark','lib','src','README.md','pom.xml','LICENSE','Dockerfile']+[s['path'] for s in sources['sketch_sources']]),
('m','../implementation',['datasets/original','lib','method','scripts','pom.xml','requirements.txt','spec/single','theory/retention/proof.md','Dockerfile']),
('f','flie-git',['*.py','README.md','requirements.txt']),
('l','../rq4-work/sketch',['*.py','README.md','requirements.txt','LICENSE.md'])]:
 r=Path('upstream',k); r.mkdir(parents=True,exist_ok=True)
 git=['git','-c','core.autocrlf=false','-C',repo]; sha=sources[k]['commit']
 print(k,sp.check_output(git+['remote','get-url','origin']).decode().strip(),sha)
 assert sp.check_output(git+['rev-parse',sha+'^{commit}']).decode().strip()==sha
 if k=='a':print('release diff',sp.check_output(git+['diff','--stat','v1.0.2',sha,'--','src','lib','pom.xml']).decode())
 if k=='f':
  for ln in sp.check_output(git+['ls-tree','-r',sha]).decode().splitlines():
   meta,path=ln.split('\t',1)
   if path.endswith('.py') or path in inc:
    if path.startswith(('tests/', 'experiments/', 'traces/')): continue
    file=r/path
    assert file.resolve().is_relative_to(r.resolve())
    file.parent.mkdir(parents=True,exist_ok=True)
    file.write_bytes(sp.check_output(git+['cat-file','blob',meta.split()[2]]))
  continue
 with sp.Popen(git+['archive','--format=tar',sha]+inc,stdout=sp.PIPE) as p:
  with tarfile.open(mode='r|',fileobj=p.stdout) as tar:
   for entry in tar:
    if entry.isfile():
     file=r/entry.name
     assert file.resolve().is_relative_to(r.resolve())
     file.parent.mkdir(parents=True,exist_ok=True)
     file.write_bytes(tar.extractfile(entry).read())
  p.stdout.read()
  assert p.wait()==0
sp.run(['python','-B','kit/verify_plan.py','--atlas-root','upstream/a','--macro-root','upstream/m'],check=True)
