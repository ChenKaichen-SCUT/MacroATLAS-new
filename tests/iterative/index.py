"""Read-only correspondence index. R6 locations and outcomes are historical only."""
import ast,csv,hashlib,re,sys
from collections import defaultdict
from pathlib import Path
root=Path(__file__).resolve().parents[2]
dst=Path(sys.argv[1])
def rows(name,sep='\t'):
    with (root/name).open(encoding='utf8') as inp:
        return list(csv.DictReader(inp,delimiter=sep))
def emit(name,seq):
    with (dst/name).open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(seq[0]),delimiter='\t',lineterminator='\n')
        w.writeheader()
        w.writerows(seq)
ids={r['id']:r for r in rows('spec/round6/functions.tsv')}
prior={r['rule']:r for r in rows('spec/round6/review.tsv')}
ob=rows('theory/iterative/obligations.psv','|')
assert len(ob)==len(prior)==77 and [r['rule'] for r in ob]==list(prior)
assert len(ids)==253
for k,r in prior.items():
    for field,role in [('production','producer'),('checker','checker')]:
        assert set(r[field].split())=={n for n,t in ids.items() if t['role']==role and k in t['rules'].split()}
new={
'frontend.envelope_object':'BYTES SOURCE DIRECT BUDGET',
'frontend.envelope_object.integer':'BYTES BUDGET',
'source.envelope_fields':'BYTES SOURCE DIRECT BUDGET',
'search.validate_return':'MODEL EVENT UNCERTAIN ENTRY',
'certificate._pool':'CERT LEVELS CACHE SOURCE',
'certificate.schedule':'CERT EVENT UNCERTAIN',
'certificate.external_path':'CERT DIRECT INVOKE SOURCE',
'verify_source_certificate.versioned':'ENTRY INVOKE DIRECT SCHEMA CERT'}
extra={'search.solve':'UNCERTAIN EVENT INVOKE BYTES','certificate.verify':'EVENT CACHE INVOKE',
       'frontend.Parser.expr':'TYPES','source.Grammar.atom':'TYPES','certificate.all_graphs':'CACHE'}
current={}
back=defaultdict(set)
def add(key,a,b,sites):
    assert key in ids or key in new,key
    assert key not in current,key
    old=ids.get(key,dict(role=role,path=str(path),lines='added',rules=new.get(key)))
    assert old['path']==str(path)
    rules=list(dict.fromkeys((old['rules']+' '+extra.get(key,'')).split()))
    assert set(rules)<=set(prior)
    current[key]=dict(id=key,path=str(path),base=old['lines'],lines=f'{a}-{b}',role=old['role'],
                      rules=' '.join(rules),sha256=digest,sites=sites)
    for caller in old.get('callers','').split():
        # Old source locations are never interpreted as current line numbers.
        text=re.sub(r'@\d+$','',caller)
        if (key,text) in {('source.truth','certificate.all_graphs'),('search.config','search.solve'),
                          ('frontend.distinct','search.solve'),('frontend.distinct','frontend.load'),
                          ('frontend.distinct','frontend.compile_bytes'),('source.unique','source.inputs'),
                          ('frontend.require','frontend.load'),('source.unique','certificate.verify'),
                          ('backends.Alloy.close','search.Run.fixed_scope'),('backends.SMT.close','search.solve')}:
            continue
        back[key].add(text)
paths={r['path'] for r in ids.values()}|{str(f.relative_to(root)) for f in (root/'method/release').glob('*.py')}
for filename in sorted(paths):
    path=Path(filename)
    data=(root/path).read_bytes()
    digest=hashlib.sha256(data).hexdigest()
    lines=data.decode().splitlines()
    name=path.stem
    role='checker' if name in ('verify_source_certificate','source','model','certificate') else 'producer'
    if path.suffix=='.kt':
        key=name+('.dispatch' if name=='ReleaseEntry' else '.main')
        a=next(i for i,x in enumerate(lines,1) if ('fun dispatch(' if name=='ReleaseEntry' else 'ReleaseEntry.dispatch(') in x)
        add(key,a,len(lines) if name=='ReleaseEntry' else a,'dispatch')
        continue
    if path.suffix=='.java':
        starts=[next(i for i,x in enumerate(lines,1) if t in x) for t in ['class Timing','void execute','void main']]+[len(lines)+1]
        for j,f in enumerate(['Timing.solve','execute','main']):
            add(name+'.'+f,starts[j],starts[j+1]-1,'worker')
        continue
    tree=ast.parse(data)
    def walk(node,key):
        if isinstance(node,(ast.FunctionDef,ast.ClassDef,ast.AsyncFunctionDef)):
            key+='.'+node.name
            if not isinstance(node,ast.ClassDef):
                if name in ('extensions','verify_source_certificate') and key not in ids and key not in new:return
                tests=defaultdict(list)
                for x in ast.walk(node):
                    if isinstance(x,(ast.If,ast.IfExp,ast.Try,ast.Return,ast.ExceptHandler,ast.Raise,ast.Compare,ast.Call)):
                        tests[type(x).__name__].append(x.lineno)
                add(key,node.lineno,node.end_lineno,' '.join(k+'='+','.join(map(str,sorted(set(t)))) for k,t in tests.items()))
        for sub in ast.iter_child_nodes(node):walk(sub,key)
    walk(tree,name)
    if name+'.@' in ids:add(name+'.@',1,len(lines),'module')
for key,parents in {
'frontend.envelope_object':'frontend.compile_bytes frontend.load search.solve',
'frontend.require':'frontend.envelope_object','frontend.Rejected.__init__':'frontend.envelope_object',
'source.check':'certificate.external_path source.envelope_fields',
'backends.MissingDecision.__init__':'backends.Alloy.close search.validate_return',
'frontend.envelope_object.integer':'frontend.envelope_object',
'frontend.distinct':'frontend.envelope_object','frontend.number':'frontend.envelope_object.integer',
'source.envelope_fields':'source.inputs source.read certificate.verify',
'source.decimal':'source.envelope_fields','source.unique':'source.envelope_fields',
'source.scan':'certificate.verify','source.inputs':'certificate.verify',
'search.validate_return':'search.Run.decide','certificate._pool':'certificate.all_graphs','certificate.schedule':'certificate.verify',
'source.truth':'certificate._pool','certificate.external_path':'certificate.verify verify_source_certificate.main',
'verify_source_certificate.versioned':'verify_source_certificate.verify verify_source_certificate.main',
'verify_source_certificate.read':'verify_source_certificate.versioned',
'backends.Alloy.close':'search.solve','domain.tiny.check_deadline':'domain.tiny'}.items():
    back[key].update(parents.split())
assert set(current)==ids.keys()|new.keys()
for key,row in current.items():
    row['callers']=' '.join(sorted(back[key]))
    assert row['callers'],key
emit('functions.tsv',list(current.values()))
rows_out=[]
for k,r in prior.items():
    def names(kind):return [n for n,v in current.items() if v['role']==kind and k in v['rules'].split()]
    pr,ck=names('producer'),names('checker')
    assert pr and ck
    rows_out.append(dict(rule=k,proof=r['proof'],requires=r['dependencies'],producer=' '.join(pr),
                         consumer=r['consumer'],checker=' '.join(ck),failure=r['otherwise'],trust=r['shared']))
emit('paths.tsv',rows_out)
print('R6',len(ids),'added',len(new),'removed 0 moved 0 current',len(current),'rules',len(prior))
print('added:',sorted(new))
