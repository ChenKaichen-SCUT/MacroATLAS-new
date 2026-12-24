from shared import *
import tempfile
base=Path(__file__).resolve().parents[1]/'protocol'
sys.path.insert(0,str(base))
import summarize_pairs as pairs
work=Path('vm/check/runs')
output=Path('out/protocol')
k=Model('m217')
cases={}
def mark(c,**evidence):cases[c]=dict(status='PASS',**evidence)

def check():
    runs={};backends=[]
    for t in load('probes/calls.json')['calls']:
        name=t['id'];tool=t['tool'];d=work/(name+'-'+tool)
        r=rawcheck(d)
        assert all(t[u]==r[u] for u in t) and r['exit_code']==0 and not r['deadline']
        f=Path('probes')/t['file']
        std=(d/'stdout').read_text()
        assert fhash(f)==t['sha256']
        rec={'input':t['sha256'],'receipt':fhash(d/'receipt.json')}
        if tool.startswith('A'):
            calls=(d/'out/exec').read_text().splitlines()
            ev=[s for s in calls if (('execve(' in s and ('--_run' in s or 'open-wbo' in s)) or 'Atlas.jar", O_RDONLY' in s) and 'ENOENT' not in s]
            rec['backend_invocations']=sum('execve(' in a and 'open-wbo' in a for a in ev)
            assert any('--_run' in a and 'OpenWBOWeighted' in a for a in ev)
            if name in ('P1','P2','smoke-A'):
                assert rec['backend_invocations']>0
                backends.append(dict(case=name,tool=tool,evidence=ev))
            rec['native']=list(csv.reader(std.splitlines()))[-1][-1]
        if tool.startswith('S'):
            rec['native']=std.strip().split('Complete LTL formula: ')[-1]
            if tool=='S':
                ast=tup(load(d/'out/formula.json'));assert prefix(ast)==rec['native']
                rec['formula']=prefix(replace(ast,{x:'x'+str(i) for i,x in enumerate(string.ascii_lowercase)}))
        if tool=='M':
            from delivery import certify
            m=load(d/'out/native/result.json')
            rec['verified']=certify(f,d/'out/native')
            assert rec['verified']['status']==m['status']
            assert m['status']==('UNSAT' if name=='fixed-bad' else 'OPTIMAL')
        if tool=='A' and name=='fixed-bad':assert rec['native']=='UNSAT'
        if tool in ('A','M') and name!='fixed-bad':
            root,nodes,ids=decode_m(m['witness']) if tool=='M' else decode_a(load(d/'out/graph.json'))
            ast,reach=graph_ast(root,nodes)
            rec['formula']=prefix(ast)
            score_set=re.findall(r'(\w+)->(\w+)',f.read_text())
            vec=score(nodes,ids,reach,score_set)[0];rec['cost']=vec
            if tool=='M':assert vec==m['objective']
            else:assert rec['native']==rec['formula']
            if name.startswith(('P1','P2')):
                assert vec==([2,4] if name.startswith('P1') else [2,3])
                assert rec['formula']==('G(&(F(x0),x0))' if name.startswith('P1') else 'G(&(F(x0),F(x0)))')
            if name=='fixed-ok':assert vec==[2,3]
            if name=='smoke-B':assert vec==[3,4]
        if name=='repeat':assert rec['formula']=='G(G(&(x0,x0)))'
        if name.startswith('smoke') and tool in ('M','A','S'):assert rec['formula']=='G(->(x0,F(x1)))'
        runs[d.name]=rec
    for x in ('P1','P2','smoke-A'):
        a,b=[runs[x+'-'+v] for v in ['A0','A']]
        assert a['native']==b['native'] and a['backend_invocations']==b['backend_invocations']
    assert runs['smoke-A-S']['native']==runs['smoke-A-S0']['native']
    inputs=base/'example/input'
    trace,hashes=readback(inputs/'A.trace',inputs/'S.trace',(inputs/'S.sketch').read_text().strip())
    assert [x[1] for x in trace]==[4,0,6]
    assert val(('X','p'),['p'],0) and val(('X',('X','p')),['q','p'],1)
    assert val(('U','p','q'),['p','p','q'],1) and not val(('U','p','q'),['p'],0)
    assert all(val(('G',('->','x0',('F','x1'))),word_events(v),j)==b for b,j,v in trace)
    mark('C01',loops=[4,0,6],native_hashes=hashes)
    count=0
    for op in ('WU','R','X','U'):
        a=(op,'p','q') if op!='X' else ('X','p')
        assert spot.are_equivalent(spot.formula(infix(a)),spot.formula(infix(normalize(a))))
        for n in range(1,5):
            for w in itertools.product(['p','q',None],repeat=n):
                for j in range(n):
                    assert truth(a,w,j)==truth(normalize(a),w,j);count+=1
    assert not equal([0,1],0,[0,1,1],1)
    try:k.walk([0,1,3],1)
    except AssertionError:pass
    else:raise AssertionError
    mark('C02',valuations=count)
    mask=('G',('G',('&','x0','?1')))
    assert matches(mask,('G',('G',('&','x0',('F','x0')))))
    assert not matches(mask,('G',('F',('&','x0','x1'))))
    mark('C03',repeated='repeat',smoke='smoke-A')
    mark('C04',positive='fixed-ok',negative='fixed-bad',repair='smoke-B')
    alternatives={}
    for test,target in [('P1','x0'),('P2','F0')]:
        vs=[]
        for child in ('F0','x0'):
            e={('G0','And0'),('And0','F0'),('F0','x0'),('And0',child)}
            vs.append([len(e&{('G0','And0'),('And0',target)}),len(e)])
        assert max(vs,key=lambda v:(v[0],-v[1]))==runs[test+'-A']['cost']
        alternatives[test]=vs
    mark('C05',probes=alternatives,order=['F0','x0'],permutations=['rename','reverse'])
    x,y,z=['i'+a for a in ['ai1_ce1','usr1_ai2_re5','usr1_ai4_re3']]
    p=Products(k,[x,y,z]);ref=('G',('->',x,('F',y)));bad=('G',('->',x,('F',z)))
    ce=p.test(infix(ref)+' xor '+infix(bad))
    assert ce['exists']
    ev=k.walk(ce['edges'],ce['loop'])[1];j=ce['loop']*2
    assert val(ref,ev,j)!=val(bad,ev,j)
    same=p.test(infix(ref)+' xor ('+infix(ref)+' & G !("'+x+'" & "'+y+'"))')
    assert not same['exists']
    assert all(val(('G',('->','x0',('F','x3'))),word_events(v),j)==b for b,j,v in trace)
    hidden=k.walk([0,1,4,10],0)[1];assert val(ref,hidden,0) and not val(bad,hidden,0)
    mark('C06',overfit=ce,equivalent=same)
    empty=type('Empty',(),dict(start=0,edges=[],n=1))()
    assert p.test('1')['exists'] and not p.test('0')['exists'] and not Products(empty,[]).test('1')['exists']
    assert any(not x['official'] and not x['pos']['exists'] for x in load('audit/m217/properties.json'))
    mark('C07',empty=False,constant_positive=True,constant_negative=False)
    states=[early(*v) for v in [(0,True,'SAT','',''),(0,False,'SAT','OutOfMemoryError',''),(0,False,'','',''),(0,False,'ERR:child','','')]]
    assert states==['TIMEOUT','OOM','NO_OUTPUT','ERROR']
    with tempfile.TemporaryDirectory() as td:
        try:rawcheck(Path(td))
        except FileNotFoundError:pass
        else:raise AssertionError
    assert early(0,False,'java.lang.StackOverflowError','','')=='SOE'
    mark('C08',synthetic=states,missing='refused')
    for b,j,v in trace:
        a,h=align(v,j,14);assert equal(v,j,a,h)
        assert [s[::-1][::-1] for s in a]==a
    assert all(not set(s)&{'phi','answer','solution','model','beta','holdout'} for s in load('probes/calls.json')['calls'])
    mark('C09',reversible=True)
    with tempfile.TemporaryDirectory() as td:
        s,r=Path(td)/'schedule',Path(td)/'results'
        plan=dict(pack_id='k',component_id='c',property_id='p',task_kind='repair',pool='repair_pair',seed='17',grade='T',train_bundle_sha256='a'*64,tool_order='MA')
        table(s,header('schedule'),[plan])
        row={k:v for k,v in plan.items() if k in header('results')}
        m,a=[dict(row,tool=t,delivery='ERROR',equiv='NA',wall_s='1',evidence_path='e') for t in 'MA']
        table(r,header('results'),[m,a]);assert pairs.count(s,r)[0]['n']==1
        for bad in [[m],[m,a,m],[m,dict(a,seed='41')],[m,dict(a,grade='P')]]:
            table(r,header('results'),bad)
            try:pairs.count(s,r)
            except ValueError:pass
            else:raise AssertionError
    mark('C10',rejected=['missing','duplicate','seed','grade'])
    save(output/'preflight.json',dict(cases=cases,observations=runs,backend=backends))
    print('PASS',list(cases))
if __name__=='__main__':check()
