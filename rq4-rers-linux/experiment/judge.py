"""Evidence-based delivery judgement. No import from any learner."""
from oracle import frozen,locations,leaves,replace,text,eval_at
from structure import graph,labels,holes,cost
from cert import certificate
from host import read,sha
from pathlib import Path
from string import ascii_lowercase
import csv,json,re,traceback
def classify(rec,out,err,kernel):
    data=out+'\n'+err
    hits=[]
    if rec['deadline'] or rec['elapsed_ns']>=180_000_000_000:hits.append('TIMEOUT')
    tests=[('SOE',r'StackOverflowError'),('OOM',r'OutOfMemoryError|MemoryError|out of memory'),
           ('TIMEOUT',r'\bTIMEOUT\b|,TO,-'),('CAPACITY',r'\bCAPACITY\b|CapacityExceededException'),
           ('PARSE_REJECT',r'ParseException|Syntax error|ErrorSyntax|parse error|ParserError|parsing failed'),
           ('UNSUPPORTED',r'\bUNSUPPORTED\b|UnsupportedOperationException')]
    matched=[(m.start(),v) for v,pattern in tests if (m:=re.search(pattern,data,re.I))]
    hits.extend(v for _,v in sorted(matched))
    if re.search('oom-kill|Killed process',kernel,re.I):hits.append('OOM')
    if rec['exit_code'] or re.search(r'ERR:|Exception in thread|Traceback \(most recent call last\)',data):hits.append('ERROR')
    return list(dict.fromkeys(hits))
def stage(d,err):
    for pattern,s in [(r'TaskParser|readFromFile|parseTask','parse'),(r'generateTrace|generateAlloyModel|CompParser|CompUtil|edu\.mit\.csail\.sdg\.parser|ErrorSyntax','encoding'),(r'getLTL2|substitute_sketch','decode'),(r'execute_command|Solver\.check|Translator\.translate','solve')]:
        if re.search(pattern,err):return s
    return 'unknown'
def native_m(w,aps,required):
    ids=w['names'];seq=w['nodes']
    assert set(ids)==set(required) and len(set(ids.values()))==len(ids)
    var={i:k for k,i in ids.items()}
    assert all(type(i)==int and 0<=i<len(seq) for i in var)
    seen=[]
    for i,(a,ch) in enumerate(seq):
        if a in aps:
            assert not ch and i not in var
            var[i]=a;seen.append(a)
        else:
            assert a in labels and ch
            var.setdefault(i,'node-'+str(i))
    assert sorted(seen)==sorted(aps) and len(set(var.values()))==len(seq)
    return var[w['root']],{var[i]:[labels[a],[var[j] for j in ch]] for i,(a,ch) in enumerate(seq) if a not in aps}
def native_a(g,aps,required):
    sig=g['sigs'];raw=g['nodes'];ids={};types={}
    assert sorted(raw)==sorted(sig['DAGNode'])
    assert {k for k in sig if re.fullmatch(r'(?:And|Or|G|X|Until|Imply|F|Neg)\d+',k)}==set(required)
    for v in [*aps,*required]:
        i,=sig[v];assert i in raw and i not in ids
        ids[i]=v
    assert sorted(sig['Literal'])==sorted(sig[v][0] for v in aps)
    for k in [*labels,'Literal']:
        for i in sig[k]:
            assert i not in types
            types[i]=k
    assert types.keys()==raw.keys()
    for j,i in enumerate(sorted(raw)):ids.setdefault(i,'node-'+str(j))
    nodes={}
    for i,(l,r) in raw.items():
        if types[i]=='Literal':assert l is r is None and ids[i] in aps
        else:
            assert l is not None
            nodes[ids[i]]=[labels[types[i]],[ids[l]]+([] if r is None else [ids[r]])]
    return ids[g['root']],nodes
def edit(nodes,t):
    delta=[];target=[];active=set()
    def visit(k):
        if k in nodes and k not in active:
            active.add(k)
            for x in nodes[k][1]:visit(x)
    visit(t['root'])
    for v,(_,children) in t['old'].items():
        for i,x in enumerate(children):
            y=nodes[v][1][i];z=t['target'][v][1][i]
            if x!=y:delta.append([v,i,x,y])
            if x!=z:target.append([v,i,x,z])
    return dict(port_changes=len(delta),changes=delta,reference_changes=target,
        same_edit_locations=[e[:2] for e in delta]==[e[:2] for e in target],
        same_old_ports=target==delta,active_changed_ports=sum(e[0] in active for e in delta))
def literals(aps,word):
    return [{x for x,b in zip(aps,s,strict=True) if b=='1'} for s in word]
def judge(d,b,task=None,prior=None):
    rec=read(d/'receipt.json');tool=rec['tool']
    assert tool in ['M','A','S'] and sha(d/'input.trace')==rec['trace']
    out,err,kernel=[(d/f).read_text(errors='replace') for f in ('stdout','stderr','kernel')]
    data=out+'\n'+err
    a=d/'out';m=a/'native';aps=b['aps'];q=b['q'];spec=b['structure'];required=spec.get('names',{})
    final=q+len(aps)
    info=dict(flags=classify(rec,out,err,kernel),phase=stage(d,data),final_scope=final,
        certificate='NA',backend='UNKNOWN',exit_code=rec['exit_code'],tree_rss_kib=rec['peak_tree_rss_kib'],cpu_s=rec['cpu_s'])
    if tool=='A':
        queries=(a/'queries.tsv').read_text().splitlines() if (a/'queries.tsv').is_file() else []
        info.update(queries=queries,scopes=[int(v.split('\t')[0]) for v in queries if v.split('\t')[0].isdigit()],
            backend='EXEC_OBSERVED' if any('open-wbo' in c[0] for c in rec['processes'].values()) else 'UNKNOWN')
    if tool=='S':info.update(initial_sat='SAT' in out.splitlines(),complete=(a/'formula.json').is_file())
    if tool=='M' and (m/'result.json').is_file():
        try:
            meta=read(m/'result.json')
            info.update(native_status=meta['status'],failedStage=meta.get('failedStage'),proof_level=meta.get('proofLevel'),
                actualCalls=meta.get('actualCalls'),declared=meta.get('objective'))
            if meta.get('actualCalls'):info['phase']='solve'
        except (ValueError,KeyError):pass
    def fail(code):
        info['delivery']=code
        if code not in info['flags']:info['flags'].append(code)
        info['diagnostic']=next((x.strip()[:240] for x in (data+'\n'+kernel).splitlines() if re.search('Error|Exception|ERR:|TIMEOUT|CAPACITY|Killed process|UNSAT',x)),code)
        return info
    if info['flags']:return fail(info['flags'][0])
    code='INVALID'
    try:
        if tool=='S':
            if 'UNSAT' in out.splitlines():return fail('NATIVE_UNSAT')
            if not info['complete']:return fail('NO_OUTPUT')
            raw=frozen(read(a/'formula.json'));info['phase']='decode'
            assert info['initial_sat'] and out.splitlines().count('Complete LTL formula: '+text(raw))==1
            f=replace(raw,dict(zip(ascii_lowercase,aps)))
            info['formula']=f
            for path,v in locations(f):
                if type(v)==str:
                    if '?' in v:return fail('NO_OUTPUT')
                    assert v in aps,path
                else:assert v[0] in labels.values() and len(v)==(2 if v[0] in '!XGF' else 3),path
            code='STRUCTURE_FAILED'
            holes(frozen(spec['mask']),f)
            n=cost(f)
            info.update(visible=n,tree_size=sum(1 for _ in locations(f)),native_ceiling=30)
            if n>q:return fail('OVER_BUDGET')
        else:
            if tool=='M':
                if not (m/'result.json').is_file():return fail('NO_OUTPUT')
                status=meta['status']
                if status=='UNSAT':return fail('NATIVE_UNSAT')
                if status!='OPTIMAL':return fail(status if status in ('TIMEOUT','UNSUPPORTED','CAPACITY','PARSE_REJECT') else 'ERROR')
                info['phase']='decode'
                code='VERIFY_FAILED';terminal=read(m/'end.json');msg=json.loads(out)
                assert terminal['closed'] and terminal['resultHash']==sha(m/'result.json')
                assert all(msg[k]==meta[k] for k in ('status','objective','elapsedNs','diagnostic'))
                assert sha(m/'input.trace')==rec['trace']==meta['sourceHash'] and meta['domain']=='COMPLETE@final-scope'
                result=certificate(d) if prior is None else prior
                info.update(cert_check=result,certificate=result['status'])
                if result['status']=='VERIFY_FAILED':return fail(code)
                if result['status']=='VERIFIED':
                    ck=json.loads(result['stdout'])
                    assert ck['verificationScope']=='external-invocation' and all(ck[k]==meta[k] for k in ('status','objective','gains'))
                scope=meta['effectiveScope'];assert scope==final
                root,nodes=native_m(meta['witness'],aps,required)
            else:
                rows=[x for x in csv.reader(out.splitlines()) if x and x[0]=='/in/job.trace']
                if not rows:return fail('NO_OUTPUT')
                if rows[0][-1]=='UNSAT':return fail('NATIVE_UNSAT')
                if not (a/'graph.json').is_file():return fail('NO_OUTPUT')
                info['phase']='decode'
                g=read(a/'graph.json');scope=g['scope']
                assert len(rows)==1 and len(queries)==len(info['scopes']) and info['scopes'][-1]==scope
                order=list(range(min(max(q//2,3),6),final+1,2))
                if order[-1]<final:order.append(final)
                assert info['scopes']==order[:len(queries)]
                assert all(z.split('\t')[-1]=='OpenWBO Weighted' for z in queries)
                root,nodes=native_a(g,aps,required)
            info.update(root=root,graph=nodes,actual_scope=scope)
            if len(nodes)>q:return fail('OVER_BUDGET')
            code='STRUCTURE_FAILED'
            f,detail=graph(root,nodes,spec,aps,q,scope)
            info.update(detail,formula=f)
            if required:
                info['editable_rate']=info['editable_kept']/info['editable_total'] if info['editable_total'] else None
                if task:info.update(edit(nodes,task))
            code='VERIFY_FAILED'
            if tool=='M':assert detail['cost']==meta['objective']
            else:assert rows[0][-1]==text(f)
        code='INVALID';info['phase']='training'
        bad=[k for k,(y,j,w) in enumerate(b['traces']) if eval_at(f,literals(aps,w),j)!=y]
        info.update(train_errors=len(bad),first_error=bad[0] if bad else None)
        if bad:return fail('INVALID')
        info.update(delivery='LEGAL',phase='delivered')
        return info
    except (AssertionError,ValueError,KeyError,IndexError,TypeError,FileNotFoundError,UnboundLocalError) as ex:
        z=traceback.extract_tb(ex.__traceback__)[-1]
        info['violation']=[Path(z.filename).name,z.lineno,z.line,type(ex).__name__,str(ex)[:200]]
        return fail(code)
