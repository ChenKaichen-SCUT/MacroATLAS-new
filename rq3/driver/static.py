"""G2. Syntax, build identity, call sites, and original-byte inventory only."""
from pathlib import Path
import ast,csv,json,sys,hashlib
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'audit/concrete'))
from source import parse,identity,ARITY
H=lambda b:hashlib.sha256(b).hexdigest()
def digest(x):return H(json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode())
def read(p):return json.loads((root/p).read_bytes())
def sha(p):return H((root/p).read_bytes())
def csvs(name):return list(csv.DictReader((root/'plan'/name).open(encoding='utf8')))
proto={'BASE':'rq3-base-v1','A_ONLY':'rq3-a-only-v1','FULL':'prefix-cnf-4-retention'}
filename='method/release/search.py'
def inventory():
    sys.path.insert(0,str(root/'trees/FULL/method'))
    from release import frontend,domain
    result={}
    for t in csvs('tasks.csv'):
        view=root/'inputs'/t['task_id']/'original.trace'
        data=view.read_bytes()
        s=parse(data)['inv']
        assert H(data)==s['sha']==t['original_sha256'] and len(data)==int(t['bytes'])
        assert hashlib.sha1(b'blob %d\0'%len(data)+data).hexdigest()==t['git_blob']
        request,raw,p=frontend.load(view)
        a=domain.allocate(p)
        assert raw==data and json.loads(request)==dict(schema=1,trace='original.trace',B=s['s'])
        assert s['n']==p['n'] and s['q']==p['q'] and s['s']==p['B']==a['request']
        assert a['aliases']==s['bases'] and a['effective']==s['n']+s['C'] and not p['optional']
        assert {k:a['signatures'][k]['cap'] for k in p['ops']}==s['caps']
        assert {k:v[1] for k,v in p['names'].items()}==s['decl']
        assert [row[1:] for row in s['rows']]==p['traces']
        goals=[]
        def visit(x):
            if x[0] in frontend.OBJECTIVE:goals.append([x[0],x[2]])
            if x[0] in ('and','implies','if','qall'):
                for y in x[2 if x[0]=='and' else 3:]:visit(y)
        for _,rank,owner,expr in p['facts']:
            assert rank is None
            visit(expr)
        assert not p['objectives'] and t['objective']==s['objective']
        assert goals==([['maxsome',2]] if s['objective']=='maxR_minE' else [])
        C,n=s['C'],s['n'];w=n+C
        roles=int(bool(s['caps']))+int(any(ARITY[k]==2 for k in s['caps']))
        result[t['task_id']]=dict(inventory=identity(s),original_sha256=s['sha'],final_scope=w,
            n=n,C=C,s=s['s'],objective=s['objective'],changes=s['changes'],allocation=digest(a),
            mixed_lengths=len({len(z[-1]) for z in s['rows']})>1,default_ceiling=-1,
            ports=roles*C*(n+w-1)//2,matrixBytes=8*w*w,request_hash=H(request))
    assert len(result)==623
    return result

def inspect():
    native=read('plan/g0.json')['native']
    upstream=read('plan/upstream.json')
    for p in ['source.py','check.py']:
        assert sha('audit/concrete/'+p)==upstream['rq12']['files']['rq12/concrete/'+p][1]
    trees={}; ranges=[]; calls={}; production={}
    for arm in ('FULL','BASE','A_ONLY'):
        d=root/'trees'/arm
        jobs={p.relative_to(d).as_posix():sha(p) for p in sorted(d.rglob('*')) if p.is_file()}
        assert jobs.keys()==native.keys()
        diff=[k for k in jobs if jobs[k]!=native[k]]
        assert diff==([] if arm=='FULL' else [filename])
        assert jobs['lib/AlloyMax-1.0.3.jar']=='724cd5ed894e8ea2df773654db143fbe13144acd42bda2ed0cf833af72c7ec22'
        assert 'target/classes/ReleaseSolver.class' in jobs
        for k,x in jobs.items():
            if not k.startswith('target/') and k!=filename:assert upstream['source']['files'][k][1]==x
        files=sorted((d/'method/release').glob('*.py'))
        build=H(b''.join((p.name+':'+sha(p)+'\n').encode() for p in files))
        trees[arm]=dict(digest=digest(jobs),files=jobs,build=build,protocol=proto[arm],changed=diff)
        byname={}; edges={}
        for file in [*files,d/'scripts/solve_extensions.py']:
            b=file.read_bytes();code=ast.parse(b)
            compile(b,str(file),'exec')
            for block in [code]+[n for n in code.body if isinstance(n,ast.ClassDef)]:
                for f in block.body:
                    if not isinstance(f,ast.FunctionDef):continue
                    key=(getattr(block,'name','')+'.'+f.name).strip('.')
                    ranges.append([arm,file.relative_to(d).as_posix(),key,f.lineno,f.end_lineno,H(b)])
                    if file.name!='search.py':continue
                    byname[key]=f
                    edges[key]=[ast.unparse(x.func) for x in ast.walk(f) if isinstance(x,ast.Call)]
        calls[arm]=edges
        if arm=='FULL':production=byname
        for k in ['Run.decide','Run.check_sat','Run.exchange','Run.segment','Run.lex','Run.inherit','build_id']:
            assert ast.dump(production[k])==ast.dump(byname[k])
        assert proto[arm] in [x.value for x in ast.walk(byname['Run.__init__']) if isinstance(x,ast.Constant)]
        e=edges['Run.execute']
        assert e.count('rectangles.layout')==1 and e.count('domain.allocate')==1
        if arm=='BASE':
            assert not set(e)&{'domain.bound','active_bounds.derive','active_bounds.outside','rectangles.start','self.first','self.inherit'}
            assert 'self.neutral_targets' in edges['Run.begin_prefix'] and 'Run.first' not in byname
            assert not any(isinstance(x,ast.While) for x in ast.walk(byname['Run.execute']))
        else:
            assert all(e.count(x)==1 for x in ('domain.bound','active_bounds.derive','active_bounds.outside','rectangles.start','self.first'))
        if arm!='FULL':
            assert 'self.inherit' not in e and 'self.current_negative' in e
            for x in ast.walk(byname['Run.execute']):
                if isinstance(x,ast.Call) and ast.unparse(x.func) in ('self.first','self.decide'):
                    assert ast.literal_eval(x.args[0])=='FEASIBLE'
            for k in ('Run.execute','Run.first'):
                for x in ast.walk(byname[k]) if k in byname else []:
                    if isinstance(x,ast.Call) and isinstance(x.func,ast.Attribute) and x.func.attr=='update':
                        assert 'k' not in [z.arg for z in x.keywords]
    assert len({x['build'] for x in trees.values()})==3
    return trees,ranges,calls
if __name__=='__main__':
    trees,ranges,calls=inspect(); records=inventory()
    def save(p,v):(root/p).write_bytes((json.dumps(v,sort_keys=True,indent=1)+'\n').encode())
    save('plan/inventory.json',records)
    save('variants/whitelist.json',trees)
    save('proof/calls.json',calls)
    with (root/'proof/locations.tsv').open('w',encoding='utf8',newline='') as file:
        writer=csv.writer(file,delimiter='\t',lineterminator='\n')
        writer.writerow(['arm','file','function','start','end','sha256'])
        writer.writerows(ranges)
    print('STATIC_OK',len(ranges),len(records),'changes',sum(bool(x['changes']) for x in records.values()))
