from pathlib import Path
import sys, json, csv, hashlib, shutil, collections
e=Path(__file__).resolve().parent
r=e/'r4'
sys.path.insert(0,str(r/'scripts'))
import verify_source_certificate as check
cases=Path(sys.argv[1]) if len(sys.argv)>1 else e.parent/'round4-evidence/joint-01/r4/run'
for eng in ('macro','atlas-b','smt'):
 base=cases/f'A01-{eng}-full-off'
 raw=(base/'input.trace').read_bytes()
 print(eng,check.verify(base/'request.json',base,True,raw))
 for contradiction in [False,True]:
  folder=e/f'hidden{contradiction}-{eng}'
  if not folder.exists():shutil.copytree(base,folder)
  p=folder/'source-proof.json'
  metadata=json.loads(p.read_bytes())
  n=0
  for fn in metadata['files']:
   if not fn.endswith(('.als','.smt2')):continue
   s=(base/fn).read_text()
   if fn.endswith('.als'):
    s="fact Inserted { "+("no univ" if contradiction else "some univ")+" }\n"+s
   else:s=s.replace('(check-sat)','(assert '+str(not contradiction).lower()+')\n(check-sat)')
   (folder/fn).write_bytes(s.encode())
   metadata['files'][fn]=check.sha(s.encode())
   n+=1
  p.write_text(json.dumps(metadata))
  print(eng,contradiction,n,check.verify(base/'request.json',folder,True,raw))
rows=list(csv.DictReader((r/'datasets/benchmark/manifest.csv').open()))
import subprocess
blobs=dict((p.split("\t")[1][10:],p.split()[2]) for p in subprocess.check_output(["git","-C",str(e/'atlas'),"ls-tree","-r","HEAD","benchmark"],text=True).splitlines())
for row in rows:
 for a,b in [('original','original_sha256'),('benchmark','input_sha256')]:
  assert check.sha((r/'datasets'/a/row['task']).read_bytes())==row[b]
 b=(r/'datasets/original'/row['task']).read_bytes()
 assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==blobs[row['task']]
print('read only',len(rows),collections.Counter(x['category'] for x in rows))
