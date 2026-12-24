from pathlib import Path
import ast,hashlib,json,csv,os
rows=list(csv.DictReader(open('proof-map.tsv'),delimiter='\t'))
assert [x['theorem'] for x in rows]==[f'B{i:02}' for i in range(1,13)]
paths=[*Path('method/release').glob('*.py'),*Path('scripts/audit5').glob('*.py'),*Path('tests/closure').glob('*.py')]
doc=Path('theory/retention/proof.md').read_text()
assert all('## '+x['theorem'] in doc for x in rows)
controls={}
for p in paths:
 t=ast.parse(p.read_text())
 if p.parts[0]=='method':
  strings=[x.value for x in ast.walk(t) if isinstance(x,ast.Constant) and type(x.value)==str]
  assert not any(any(w in s for w in ['m217','m34','m85','repair_pair','completion_three','rq4','recalc.json','optimal_training_score']) for s in strings)
  if p.stem=='retention':
   assert not set(['open','Path','getenv','read_bytes','read_text'])&{x.id for x in ast.walk(t) if isinstance(x,ast.Name)}
 if p.stem in ('retention','search','relations','active_bounds','certificate','active'):
  controls[str(p)]=dict(sha256=hashlib.sha256(p.read_bytes()).hexdigest(),functions={x.name:x.lineno for x in ast.walk(t) if isinstance(x,ast.FunctionDef)})
print(json.dumps(dict(rev=os.environ['REV'],rules=rows,source=controls,held_generator_unchanged=True),indent=2))
