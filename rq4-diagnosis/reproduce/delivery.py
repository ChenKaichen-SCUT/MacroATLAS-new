"""Check public requirements against actual outputs, then anonymize valid ASTs."""
from shared import *
from blind import explicit
import tempfile
OUT=Path('out')
RUN=Path('vm/official/runs')
def getplan(rec):
    return OUT/'private'/rec['component_id']/str(rec['property_id'])/rec['task_kind']
def getbundle(rec):
    return load(OUT/'public_inputs'/rec['pack_id']/'bundle.json')
def subject(uid,tool):return hashof(['blind',uid,tool])[:24]

def inspect_graph(b,plan,g,tool,scope):
    root,nodes,names=(decode_a if tool=='A' else decode_m)(g)
    ast,reach=graph_ast(root,nodes)
    v=b['structure'];aps=b['aps'];q=b['q'];n=len(aps);final=q+n
    assert sorted(a for a,ls in nodes.values() if not ls)==sorted(aps)
    ops=c.Counter(a for a,ls in nodes.values() if ls)
    assert set(ops)<=set(LABELS)
    required=set(plan.get('damaged',{}))
    assert set(names)==required and len(set(names.values()))==len(required)
    assert all(nodes[y][0]==x.rstrip('0123456789') and y in reach for x,y in names.items())
    mandatory=c.Counter(a.rstrip('0123456789') for a in required)
    for bound in (scope,final):
        assert len(nodes)<=max(bound,n+len(required))
        assert all(ops[l]<=max(bound,mandatory[l]) for l in LABELS)
    assert sum(ops.values())<=q
    old=set(map(tuple,v.get('pairs',[])))
    cost,hits,edges=score(nodes,names,reach,old)
    assert edges and (hits or not old)
    details=dict(actual_scope=scope,promoted_scope=max(scope,n+len(required)),final_scope=final,
                 label_counts=ops,cost_vector=cost,global_edge_count=len(edges),
                 reachable_edge_count=sum(x in reach for x,_ in edges),operator_count=sum(ops.values()))
    if old:
        apids={l:i for i,(l,ls) in nodes.items() if not ls}
        ids=names|apids
        assert root==names[v['root']] and nodes[root][1][0]==ids[v['fixed']]
        edit=old-{(v['root'],v['fixed'])}
        moved=0;expected=set()
        for x,ys in plan['damaged'].items():
            for i,y in enumerate(ys):
                z=y if y in names else 'x'+str(plan['aps'].index(y))
                moved+=nodes[names[x]][1][i]!=ids[z]
                expected.add((x,z))
        assert old==expected
        details.update(editable_kept=len(edit&hits),editable_total=len(edit),port_changes=moved,
                       new_nodes=len(nodes)-n-len(names),editable_rate=len(edit&hits)/len(edit) if edit else None)
    return ast,details

def certify(f,native):
    with tempfile.TemporaryDirectory() as td:
        ext=Path(td)/'job.trace'
        shutil.copyfile(f,ext)
        verify=sp.run([sys.executable,'-I','-B','M/scripts/verify_source_certificate.py','--request',str(ext),
                       '--run',str(native),'--timeout-ms','180000'],capture_output=True,text=True)
    if verify.returncode:return {'rejected':verify.stderr[:600]}
    return json.loads(verify.stdout)

def decode(d,s,t,rec,certs=True):
    uid=s['pack_id'];a=t['tool']
    assert rec['candidate']==load(OUT/'protocol/plan.json')['candidate']
    assert rec['plan']==fhash(OUT/'protocol/plan.json')
    root=OUT/'public_inputs'/uid
    b=getbundle(s);p=load(getplan(s)/'plan.json')
    f=root/('sketch.trace' if a=='S' else 'input.trace')
    assert hashof(b)==s['train_bundle_sha256'] and fhash(f)==t['sha256']
    assert rec['argv'][-1]==('180' if a=='A' else 'tree' if a=='S' else '/runs/'+uid+'-M/out/native')
    assert rec['denied_paths']==4+4*(rec['uid']-3000)
    out,err,klog=((d/z).read_text(errors='replace') for z in ('stdout','stderr','kernel'))
    meta=dict(tool=a,pack_id=uid,elapsed_ns=rec['elapsed_ns'],exit_code=rec['exit_code'],denied_paths=rec['denied_paths'],
              receipt_sha256=fhash(d/'receipt.json'),response_hash=hashof(rec['files']),
              input_sha256=t['sha256'],argv=rec['argv'],raw_file_count=len(rec['files']),
              selector={'M':'SAT4J','A':'OpenWBOWeighted','S':'tree / Z3'}[a])
    evidence=d/'out'
    if a=='A':
        f0=evidence/'queries.tsv'
        queries=[l.split('\t') for l in f0.read_text().splitlines()] if f0.exists() else []
        if rec['deadline']:queries=[q for q in queries if len(q)>=3 and q[-1]=='OpenWBO Weighted']
        meta.update(scopes=[int(q[0]) for q in queries],query_hashes=[q[1] for q in queries])
        assert all(q[-1]=='OpenWBO Weighted' for q in queries)
        if queries:meta['actual_scope']=int(queries[-1][0])
    if a=='M':
        native=evidence/'native';result=native/'result.json'
        try:m=load(result) if result.is_file() else {}
        except (UnicodeError,ValueError):m={'status':'INCOMPLETE'}
        meta.update(native_status=m.get('status'),actual_scope=m.get('effectiveScope'),
                    native_diagnostic=m.get('diagnostic'),calls=m.get('actualCalls'))
        if (native/'worker.log').exists():err+='\n'+(native/'worker.log').read_text(errors='replace')
    fail=early(rec['exit_code'],rec['deadline'] or rec['elapsed_ns']>=180000000000,out,err,klog)
    if a=='A':
        meta.update(stage=('NO_QUERY' if fail=='SOE' and not queries else
                    'TRANSLATION_OR_LATER' if queries else 'SELECTOR_ONLY'),
                    native_exec='not instrumented in scoring')
    if fail=='ERROR' and a=='M' and m.get('status') in ['TIMEOUT','CAPACITY','UNSUPPORTED']:fail=m['status']
    if fail:
        meta['diagnosis']=next((x.strip()[:200] for x in (out+'\n'+err+'\n'+klog).splitlines() if re.search('Error|Exception|ERR:|TIMEOUT|CAPACITY|Killed process',x)),fail)
        if 'java.lang.StackOverflowError' in meta['diagnosis']:meta['diagnosis']='java.lang.StackOverflowError'
        return meta|dict(delivery=fail)
    if a=='S':
        if 'UNSAT' in out:return meta|dict(delivery='UNSAT')
        if not (evidence/'formula.json').is_file():return meta|dict(delivery='NO_OUTPUT')
        s_ast=tup(load(evidence/'formula.json'))
        ast=replace(s_ast,dict(zip(string.ascii_lowercase,b['aps'])))
        meta['native_formula']=s_ast
        if 'SAT' not in out or 'Complete LTL formula: '+prefix(s_ast) not in out:
            return meta|dict(delivery='INVALID')
    else:
        if a=='M':
            status=m.get('status')
            if status not in ['OPTIMAL','UNSAT']:return meta|dict(delivery=status if status in ['TIMEOUT','CAPACITY','UNSUPPORTED'] else 'ERROR')
            proof=certify(f,native) if certs else {}
            meta['certificate']=proof
            if certs and ('rejected' in proof or proof['status']!=status or proof.get('objective')!=m['objective']):
                return meta|dict(delivery='VERIFY_FAILED')
            if status=='UNSAT':return meta|dict(delivery='UNSAT')
            g=m['witness'];scope=m['effectiveScope']
            meta.update(optimization_evidence=m['proofLevel'],reported_cost=m['objective'])
            if not g or m['sourceHash']!=t['sha256'] or m['domain']!='COMPLETE@final-scope':return meta|dict(delivery='VERIFY_FAILED')
        else:
            data=[x for x in csv.reader(out.splitlines()) if x and x[0]=='/in/job.trace']
            if not data:return meta|dict(delivery='NO_OUTPUT')
            if data[-1][-1]=='UNSAT':return meta|dict(delivery='UNSAT')
            if not (evidence/'graph.json').is_file():return meta|dict(delivery='VERIFY_FAILED')
            g=load(evidence/'graph.json');scope=g['scope']
            if not queries or scope!=int(queries[-1][0]):return meta|dict(delivery='VERIFY_FAILED')
            meta.update(optimization_evidence='native first SAT, final optimum unproved')
        meta['graph']=g
        try:ast,details=inspect_graph(b,p,g,a,scope)
        except (AssertionError,ValueError,KeyError,RecursionError):return meta|dict(delivery='STRUCTURE_FAILED')
        meta.update(details)
        if (a=='M' and details['cost_vector']!=m['objective']) or (a=='A' and prefix(ast)!=data[-1][-1]):
            return meta|dict(delivery='VERIFY_FAILED')
    meta.update(formula=ast,shared_nodes=size(ast))
    if not allowed(ast,b['aps']):return meta|dict(delivery='INVALID')
    if 'mask' in b['structure'] and not matches(b['structure']['mask'],ast):return meta|dict(delivery='STRUCTURE_FAILED')
    checks=[explicit(ast,word_events(v),j)==y for y,j,v in b['traces']]
    meta['train_correct']=sum(checks)
    if not all(checks):return meta|dict(delivery='INVALID')
    if size(ast)>15:return meta|dict(delivery='OVER_BUDGET')
    return meta|dict(delivery='VALID')

def blind_request(s,r):
    p=load(getplan(s)/'plan.json')
    k=Model(s['component_id']);aps=p['aps']
    psi=replace(tup(r['formula']),dict(zip(getbundle(s)['aps'],aps)))
    return dict(aps=aps,ref=p['phi'],candidate=psi,model=[k.n,k.start,k.edges])

def validate_frozen():
    plan=load(OUT/'protocol/plan.json')
    from recheck_programs import DR
    from freeze import driver_files
    assert plan['config']==fhash(DR/'protocol/protocol.json')
    assert plan['candidate']==load(DR/'protocol/protocol.json')['pinned']['M']['rev']==load(OUT/'protocol/export.json')['commits']['M']
    assert plan['export']==fhash(OUT/'protocol/export.json') and plan['generator']==driver_files()
    assert plan['evidence']==fhash(DR/'G2.sha256')
    for f in ['schedule','tasks','preflight','samples']:
        assert fhash(OUT/'protocol'/(f+('.json' if f=='preflight' else '.csv')))==plan[f+'_hash']
    for name,expected in plan['artifacts'].items():assert fhash(name)==expected
    for name,expected in plan['generator'].items():assert fhash(Path(__file__).parent/name)==expected
    for name,expected in plan['private_hashes'].items():assert fhash(OUT/name)==expected
    assert fhash('batch/calls.json')==plan['calls_hash']
    sched=list(csv.DictReader((OUT/'protocol/schedule.csv').open()))
    calls=load('batch/calls.json')['calls']
    assert [(s['pack_id'],a) for s in sched for a in s['tool_order']]==[(t['id'],t['tool']) for t in calls]
    assert len(calls)==plan['calls'] and len({(t['id'],t['tool']) for t in calls})==len(calls)
    for s in sched:
        idx=plan['inputs'][s['pack_id']]
        assert load(OUT/s['public_inputs_index'])==idx
        assert s['grade']==plan['grades'][s['component_id']]=='T'
        assert hashof(getbundle(s))==s['train_bundle_sha256']==idx['train_bundle_sha256']
    for t in calls:
        assert fhash('batch/'+t['file'])==t['sha256']==plan['inputs'][t['id']]['s' if t['tool']=='S' else 'ma']
    return {s['pack_id']:s for s in sched},calls

def decode_all():
    sched,calls=validate_frozen()
    assert {x.name for x in RUN.iterdir() if x.is_dir()}=={t['id']+'-'+t['tool'] for t in calls}
    folder=Path('blind');folder.mkdir(exist_ok=True)
    save(folder/'calls.json',dict(probe=False))
    for t in calls:
        tag=t['id']+'-'+t['tool']
        d=RUN/tag;rec=rawcheck(d);s=sched[t['id']]
        assert all(rec[k]==v for k,v in t.items())
        result=decode(d,s,t,rec)
        res=result['delivery']
        print(tag,res,result.get('diagnosis','')[:85],flush=True)
        save(OUT/'delivery'/(tag+'.json'),result)
        if res in ('VALID','OVER_BUDGET'):
            save(folder/(subject(t['id'],t['tool'])+'.case'),blind_request(s,result))
if __name__=='__main__':decode_all()
