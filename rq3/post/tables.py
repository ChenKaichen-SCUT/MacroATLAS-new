"""Read the RQ3 run and prefix ledgers, produce all three preregistered tables. Standard library only."""
import csv,json,sys,statistics,hashlib
from pathlib import Path
from collections import Counter,defaultdict
from fractions import Fraction
ARMS=('BASE','A_ONLY','FULL')
CONTRASTS=[('A',ARMS[0],ARMS[1]),('B',ARMS[1],ARMS[2])]
KINDS='FEASIBLE EXTEND DELTA LEVEL CAPPED REWARD'.split()
NS=1000000000;B=180*NS
WORK=['actualCalls','ask_LEVEL','peakClauses','cumulativeClauses','peakVars','cumulativeVars',
      'buildNs','cnfNs','solveNs','wall_ns','closed_prefixes','verifyNs','loadNs','appendNs','transportNs','inferenceNs','cleanupNs']
RKEYS=('slot_id task_id track arm block within rotation tool timeout_ms original_sha256 build protocol n C final_scope objective_kind '
 'mixed_lengths protocol_ok delivered source_valid report_ok proofLevel proof_audit success termination native_status claim capacity '
 'failedStage exit_code terminal external_timeout internal_timeout oom last_event last_seq last_complete_seq last_complete_event '
 'last_status counter_evidence evidence_limit partial native_vector recomputed_vector directions M E m0 M0 D0 E0 k0 static_conflict '
 'stop prefixes entered_second completed_first m_attempted_max m_loaded_max m_closed_max local_transfer transfer_read transfer_tight '
 'inheritances inheritNs delta_seeds EXTEND_asks DELTA_asks EXTEND_uses DELTA_uses EXTEND_steps DELTA_steps tight_asks tight_logical '
 'k_increases logicalQueries returnedCalls completedCalls verifiedCalls firstVerifiedNs elapsedNs penalty_ns unique_graphs_checked').split()+WORK+['ask_'+k for k in KINDS]
SKEYS=('slot_id task_id track arm step n C m w attempted constructed loaded closed M0 D0 E0 kBefore kAfter gains M E inherited '
       'upper reason seed base incoming_transfer transfer_read transfer_tight actualCalls logicalQueries Vars Clauses').split()+['ask_'+k for k in KINDS]
def enc(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))
def fmt(x):
    if x is None:return 'NA'
    if type(x) is float or isinstance(x,Fraction):return format(float(x),'.12g')
    if type(x) in (list,dict,bool):return enc(x)
    return str(x)
def write(p,rows,keys=None):
    with p.open('w',encoding='utf8',newline='') as file:
        names=keys or list(dict.fromkeys(k for row in rows for k in row))
        w=csv.DictWriter(file,fieldnames=names,lineterminator='\n')
        w.writeheader()
        for row in rows:w.writerow({k:fmt(row.get(k)) for k in names})
def read(path):
    with path.open(encoding='utf8') as f:
        for line in f:yield json.loads(line)
def sanitize(source,dest):
    dest.mkdir(exist_ok=False,parents=True)
    for name,keys in [('runs',RKEYS),('steps',SKEYS)]:
        with (dest/(name+'.jsonl')).open('w',encoding='utf8',newline='\n') as f:
            for x in read(source/(name+'.jsonl')):
                f.write(enc({k:x[k] for k in sorted(set(keys)&x.keys())})+'\n')
def ok(r):
    return bool(r['protocol_ok'] and r.get('delivered') and r.get('source_valid') and r.get('report_ok'))
def same(a,b):return ok(a) and ok(b) and a['recomputed_vector']==b['recomputed_vector'] and a['directions']==b['directions']
def outcome(a):
    if ok(a):return 'OK'
    if not a['protocol_ok']:return 'PROTOCOL_ERROR'
    if a['termination']=='TRANSLATION_CAPACITY':return a.get('capacity') or 'other_capacity'
    if a['termination']=='TIMEOUT':return 'timeout'
    if a['termination']=='OOM':return 'oom'
    return 'other'
def avg(group):
    if not group or any(not x['protocol_ok'] for x in group):return None
    return Fraction(sum(x['penalty_ns'] for x in group),len(group)*NS)
def median(xs):return statistics.median(xs) if xs else None
def both(a,b):return str(int(ok(a)))+str(int(ok(b)))
def sub(x,y):return None if x is None or y is None else x-y
def aggregate(src,out):
    runs=list(read(src/'runs.jsonl')); steps=list(read(src/'steps.jsonl'))
    assert len(runs)==len({r['slot_id'] for r in runs})==1869
    rows=defaultdict(dict);st=defaultdict(dict)
    for i,r in enumerate(runs,1):
        assert r['slot_id']==f'R3-{i:04d}' and r['tool']=='M' and int(r['timeout_ms'])==180000 and r['success']==ok(r)
        assert r['penalty_ns']==((r['wall_ns'] if ok(r) else B) if r['protocol_ok'] else None)
        assert r['arm'] not in rows[r['task_id']]
        rows[r['task_id']][r['arm']]=r
    assert len(rows)==623 and all(set(x)==set(ARMS) for x in rows.values())
    for s in steps:
        if s['closed']:
            k=(s['task_id'],s['arm']);assert s['m'] not in st[k]
            st[k][s['m']]=s
    pairs=[];exceptions=[];common=[];conflicts=[]
    for t,g in sorted(rows.items()):
        assert len({(r['track'],r['original_sha256'],r.get('C')) for r in g.values()})==1 or not all(r['protocol_ok'] for r in g.values())
        item=dict(task_id=t,track=g['FULL']['track'],C=g['FULL'].get('C'),original_sha256=g['FULL']['original_sha256'])
        for a in ARMS:
            r=g[a]
            for key in ('slot_id','success','recomputed_vector','directions','wall_ns','penalty_ns','termination','capacity','stop','entered_second','m0','m_loaded_max','m_closed_max',
                        'actualCalls','ask_LEVEL','peakClauses','cumulativeClauses','solveNs','inheritances','EXTEND_steps','DELTA_steps','tight_asks'):
                item[a+'_'+key]=r.get(key)
            if not ok(r):
                exceptions.append(dict(task_id=t,track=r['track'],arm=a,slot_id=r['slot_id'],native=r.get('native_status'),termination=r['termination'],
                    status=outcome(r),stage=r.get('failedStage'),exit_code=r.get('exit_code'),wall_ns=r.get('wall_ns'),penalty_ns=r.get('penalty_ns'),
                    external_timeout=r.get('external_timeout'),internal_timeout=r.get('internal_timeout'),capacity=r.get('capacity'),oom=r.get('oom'),
                    last_complete=r.get('last_complete_event'),last_sequence=r.get('last_complete_seq'),evidence_limit=r.get('evidence_limit'),
                    counterparts={x:outcome(g[x]) for x in ARMS if x!=a},first_divergence=r.get('failedStage'),blocks=not r['protocol_ok'],
                    evidence='raw/'+r['slot_id']+'/index.json'))
        for tag,x,y in CONTRASTS:
            a,b=g[x],g[y];item[tag+'_state']=both(a,b)
            good=same(a,b)
            item[tag+'_ratio']=Fraction(a['wall_ns'],b['wall_ns']) if good else None
            for key in WORK:item[tag+'_diff_'+key]=sub(a.get(key),b.get(key)) if good else None
        successful=[r for r in g.values() if ok(r)]
        if len({enc([r['recomputed_vector'],r['directions']]) for r in successful})>1 or (successful and any(r.get('claim')=='UNSAT' for r in g.values())):conflicts.append(t)
        pairs.append(item)
        left=st[t,'A_ONLY'];right=st[t,'FULL']
        for m in sorted(left.keys()|right.keys()):
            a,b=left.get(m),right.get(m)
            z=dict(task_id=t,track=item['track'],m=m,common=bool(a and b),A_ONLY_closed=bool(a),FULL_closed=bool(b))
            for key in ['gains','actualCalls','logicalQueries','base','inherited','Clauses','Vars']+['ask_'+k for k in KINDS]:
                z['A_ONLY_'+key]=a.get(key) if a else None
                z['FULL_'+key]=b.get(key) if b else None
            if a and b and a['gains']!=b['gains']:conflicts.append(t)
            common.append(z)
    out.mkdir(parents=True,exist_ok=True)
    summary=[];contrasts=[];mechanisms=[];details=[]
    for track,N in [('plain',485),('constrained',138),('all',623)]:
        group=[v for v in rows.values() if track=='all' or v['FULL']['track']==track]
        assert len(group)==N
        for x in ARMS:
            z=[g[x] for g in group];counts=Counter(r['termination'] for r in z)
            solved=sum(map(ok,z));to,cap,oom=[counts[t] for t in ('TIMEOUT','TRANSLATION_CAPACITY','OOM')]
            summary.append(dict(track=track,arm=x,N=N,solved=solved,Avg180_s=avg(z),TIMEOUT=to,CAPACITY=cap,OOM=oom,other=N-solved-to-cap-oom,
              layout=sum(outcome(r)=='layout' for r in z),gate=sum(outcome(r)=='gate' for r in z),UNSAT=counts['UNSAT'],protocol_error=counts['PROTOCOL_ERROR'],
              solved_wall_ns=sum(r['wall_ns'] for r in z if ok(r)),penalty_ns=sum((r['penalty_ns'] or 0) for r in z) if not counts['PROTOCOL_ERROR'] else None))
        for tag,x,y in CONTRASTS:
            xy=[(g[x],g[y]) for g in group]
            counts=Counter(both(a,b) for a,b in xy)
            assert sum(counts.values())==N
            equal=[(a,b) for a,b in xy if same(a,b)]
            work=[(a,b) for a,b in equal if all(r.get('counter_evidence')=='complete' and all(r.get(k) is not None for k in WORK) for r in (a,b))]
            ratios=[Fraction(a['wall_ns'],b['wall_ns']) for a,b in equal]
            c=dict(track=track,contrast=tag,X=x,Y=y,N=N,N01=counts['01'],N10=counts['10'],net=counts['01']-counts['10'],N11=counts['11'],N00=counts['00'],
                   equal_n=len(equal),Avg180_drop_s=sub(avg([a for a,b in xy]),avg([b for a,b in xy])),median_time_ratio=median(ratios),
                   faster=sum(x>1 for x in ratios),slower=sum(x<1 for x in ratios),tie=sum(x==1 for x in ratios),work_n=len(work))
            contrasts.append(c)
            base=dict(track=track,contrast=tag,N=N,work_n=len(work),equal_n=len(equal))
            for k in WORK:
                delta=[a[k]-b[k] for a,b in work]
                base['median_d_'+k]=median(delta);base['sum_d_'+k]=sum(delta) if work else None
                details.append(dict(track=track,contrast=tag,metric=k,n=len(delta),total_X=sum(a[k] for a,b in work) if work else None,
                    total_Y=sum(b[k] for a,b in work) if work else None,total_X_minus_Y=sum(delta) if work else None,median_X_minus_Y=median(delta),
                    smaller_Y=sum(x>0 for x in delta),equal=sum(x==0 for x in delta),larger_Y=sum(x<0 for x in delta)))
            for side,xx in [('X',[a for a,b in xy]),('Y',[b for a,b in xy])]:
                base[side+'_entered_second']=sum(bool(r.get('entered_second')) for r in xx)
                base[side+'_first_stop']=sum(bool(r.get('completed_first')) and r.get('stop') in ('BOUND','EMPTY') and r.get('prefixes')==1 for r in xx)
                base[side+'_first_unclosed']=sum(not r.get('completed_first') and not r.get('static_conflict') for r in xx)
                base[side+'_static']=sum(bool(r.get('static_conflict')) for r in xx)
                base[side+'_after_first_no_second']=N-sum(base[side+'_'+z] for z in ('entered_second','first_stop','first_unclosed','static'))
            for code in ('01','10'):
                subgroups=[a if code=='01' else b for a,b in xy if both(a,b)==code]
                for k in ('layout','gate','other','oom','timeout','PROTOCOL_ERROR'):
                    base[code+'_'+k]=sum(outcome(r)==k for r in subgroups)
                base[code+'_capacity']=sum(r['termination']=='TRANSLATION_CAPACITY' for r in subgroups)
            if tag=='A':
                base.update(recovered_after_guard=base['01_layout']+base['01_gate'],
                  early_bound=sum(b.get('stop')=='BOUND' and b['m_closed_max']<b['C'] for a,b in xy),
                  at_C_attempted=sum(b.get('m_attempted_max') is not None and b.get('m_attempted_max')==b.get('C') for a,b in xy),
                  at_C_closed=sum(b.get('m_closed_max') is not None and b.get('m_closed_max')==b.get('C') for a,b in xy),
                  peak_smaller=sum(b['peakClauses']<a['peakClauses'] for a,b in work),
                  peak_smaller_cumulative_larger=sum(b['peakClauses']<a['peakClauses'] and b['cumulativeClauses']>a['cumulativeClauses'] for a,b in work),
                  peak_smaller_slower=sum(b['peakClauses']<a['peakClauses'] and b['wall_ns']>a['wall_ns'] for a,b in work))
            else:
                for k in ('EXTEND_steps','EXTEND_uses','EXTEND_asks','DELTA_steps','DELTA_uses','DELTA_asks','delta_seeds','inheritances',
                          'k_increases','tight_asks','tight_logical','local_transfer','transfer_read','transfer_tight'):
                    base[k+'_tasks']=sum(bool(b.get(k)) for a,b in xy)
                    base[k+'_events']=sum(b.get(k,0) for a,b in xy)
                cs=[r for r in common if track=='all' or r['track']==track]
                base['common_m']=sum(r['common'] for r in cs)
                for side in ('A_ONLY','FULL'):
                    base[side+'_unmatched']=sum(not r['common'] and r[side+'_closed'] for r in cs)
                    for key in ['actualCalls']+['ask_'+k for k in KINDS]:
                        base[side+'_common_'+key]=sum(r[side+'_'+key] for r in cs if r['common'])
                base['inherited_zero_A_LEVEL']=sum(r['common'] and r['FULL_inherited'] and r['A_ONLY_ask_LEVEL']==0 for r in cs)
            mechanisms.append(base)
    for k,rs in [('pairs',pairs),('exceptions',exceptions),('common_m',common),('summary',summary),('contrasts',contrasts),('mechanisms',mechanisms),('work',details)]:
        write(out/(k+'.csv'),rs)
    (out/'conflicts.json').write_text(enc(sorted(set(conflicts)))+'\n',encoding='utf8',newline='\n')
    print('TABLES',len(runs),len(pairs),len(steps),len(common),len(exceptions),'conflicts',len(set(conflicts)))
if __name__=='__main__':
    if sys.flags.optimize:raise SystemExit('Disable Python optimization for audit')
    src,out=map(Path,sys.argv[1:3])
    if len(sys.argv)>3:
        assert sys.argv[3]=='--sanitize'
        sanitize(src,out);src=out
    aggregate(src,out)
