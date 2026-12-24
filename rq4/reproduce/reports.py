"""Derive reports only from the frozen design, checked outputs and timed decisions."""
from delivery import *
from blind import product_case
import math,statistics
PROTO=Path(__file__).resolve().parents[1]/'protocol'
sys.path.insert(0,str(PROTO))
from summarize_pairs import count

def ratio(a,b):return round(a/b,8) if b else 'NA'

def holdout(s,r):
    plan=getplan(s)
    p=load(plan/'plan.json')
    apmap=dict(zip(getbundle(s)['aps'],p['aps']))
    psi=replace(tup(r['formula']),apmap);k=Model(s['component_id'])
    flags=c.Counter(); correct=c.Counter(); base=c.Counter(); good=c.Counter()
    for z in load(plan/'words.json'):
        if z['partition']!='holdout':continue
        ev=k.walk(z['path'],z['loop'])[1];j=2*z['loop']
        y=z['positive']
        prediction=explicit(psi,ev,j)
        assert val(psi,ev,j)==prediction
        flags[y]+=1;correct[y]+=y==prediction
        if z['old'] is not None:
            ok=y==z['old'];base[ok]+=1;good[ok]+=y==prediction
    return dict(holdout_positive=flags[True],holdout_negative=flags[False],
                true_positives=correct[True],true_negatives=correct[False],
                balanced_accuracy=round(sum(correct[b]/flags[b] for b in (True,False))/2,8) if flags[True]*flags[False] else 'NA',
                old_wrong=base[False],old_right=base[True],fix_rate=ratio(good[False],base[False]),
                regression_rate=ratio(base[True]-good[True],base[True]))

def validated(s,a,r,blind_folder):
    file=subject(s['pack_id'],a)+'.json'
    decision=load(blind_folder/file)
    assert decision['verdict'] in ('PASS','FAIL','UNKNOWN')
    assert 0<=decision['check_s']<=60 or decision['verdict']=='UNKNOWN'
    directions=[]
    for direction,proof in decision['products'].items():
        if proof['exists']:directions.append(direction)
    expected='FAIL' if directions else 'PASS' if len(decision['products'])==2 else 'UNKNOWN'
    assert decision['verdict']==expected
    metrics=holdout(s,r)
    if expected=='PASS':
        assert metrics['holdout_positive']==metrics['true_positives'] and metrics['holdout_negative']==metrics['true_negatives']
    return decision,metrics,'+'.join(directions)

def rebuild(dest,blind_folder,receipts):
    plan=OUT/'protocol/schedule.csv'
    sched=list(csv.DictReader(plan.open()));results=[];metrics=[]
    copies=dest/'validation';copies.mkdir(exist_ok=True,parents=True)
    for s in sched:
        uid=s['pack_id']
        for a in s['tool_order']:
            tag=uid+'-'+a
            response='delivery/'+tag+'.json'
            r=load(receipts/response)
            assert r['pack_id']==uid and r['tool']==a
            delivery=r['delivery']
            d=dict(pack_id=uid,tool=a,delivery=delivery,wall_s=f"{r['elapsed_ns']/1e9:.9f}",
                   evidence_path=response,check_s='',equiv='NA',counterexample_path='')
            d.update({k:s[k] for k in ['seed','grade','pool','train_bundle_sha256']})
            q={k:r.get(k,'') for k in header('metrics')}
            q.update(actual_backend='not reached' if a=='A' and not r.get('scopes') else r['selector'],selector=r['selector'],formula_path=response if r.get('formula') else '',
                     graph_path=response if r.get('graph') else '',run_log=response,receipt_sha256=r['receipt_sha256'],
                     cost_vector=compact(r['cost_vector']) if 'cost_vector' in r else '',
                     actual_scope=r.get('actual_scope') or '',train_correct=r.get('train_correct',''),
                     shared_nodes=r.get('shared_nodes',''),editable_rate=r.get('editable_rate',''),
                     promoted_scope=r.get('promoted_scope',''),final_scope=r.get('final_scope',''),
                     diagnosis=r.get('diagnosis') or r.get('native_diagnostic') or '')
            if delivery in ('VALID','OVER_BUDGET'):
                decision,h,direction=validated(s,a,r,blind_folder)
                f='validation/'+subject(uid,a)+'.json'
                if dest!=blind_folder.parent:save(dest/f,decision)
                q.update(h,check_log=f,counterexample_direction=direction)
                if delivery=='VALID':
                    d.update(equiv=decision['verdict'],check_s=str(decision['check_s']),counterexample_path=f if direction else '')
                else:q.update(without_budget=decision['verdict'])
            results.append(d);metrics.append(q)
    folder=dest/'reports'
    table(folder/'results.csv',header('results'),results)
    table(folder/'metrics.csv',header('metrics')+['selector','receipt_sha256','train_correct','shared_nodes','promoted_scope','final_scope','editable_rate',
          'old_wrong','old_right','true_positives','true_negatives','without_budget','diagnosis'],metrics)
    pairs=count(plan,folder/'results.csv')
    save(folder/'pairs.json',pairs)
    def group(p):return p['pool'],p['seed'],p['tool']
    groups=sorted(set(map(group,results)))
    summaries=[]
    for key in groups:
        rs=[r for r in results if group(r)==key];pool,seed,a=key
        n=len(rs);l=sum(r['delivery']=='VALID' for r in rs);v=sum(r['equiv']=='PASS' for r in rs)
        summaries.append(dict(pool=pool,seed=seed,tool=a,N=n,L=l,V=v,L_N=ratio(l,n),V_N=ratio(v,n),V_L=ratio(v,l),
                model_fail=sum(r['equiv']=='FAIL' for r in rs),unknown=sum(r['equiv']=='UNKNOWN' for r in rs),
                timeout=sum(r['delivery']=='TIMEOUT' for r in rs),oom=sum(r['delivery']=='OOM' for r in rs),
                over_budget=sum(r['delivery']=='OVER_BUDGET' for r in rs),
                other=sum(r['delivery'] not in ('VALID','TIMEOUT','OOM','OVER_BUDGET') for r in rs)))
    table(folder/'summary.csv',list(summaries[0]),summaries)
    wide=[];diff=[];joint=[];outcomes=[];stability=[]
    for s in sched:
        uid=s['pack_id'];row={k:s[k] for k in ['component_id','property_id','task_kind','pool','seed','pack_id']}
        m={r['tool']:r for r in results if r['pack_id']==uid}
        g={r['tool']:r for r in metrics if r['pack_id']==uid}
        def result(a):
            if a not in m:return 'NA'
            if m[a]['delivery']=='VALID':return m[a]['equiv']
            return m[a]['delivery']
        wide.append(row|{a:result(a) for a in 'MAS'})
        for a in m:
            outcomes.append(row|dict(tool=a,L=int(m[a]['delivery']=='VALID'),V=int(result(a)=='PASS'),state=result(a)))
            if a=='M':continue
            if (result('M')=='PASS')!=(result(a)=='PASS'):
                loser=a if result('M')=='PASS' else 'M'
                diff.append(row|dict(comparator=a,passed='M' if loser==a else a,
                         failed=loser,cause=result(loser),direction=g[loser]['counterexample_direction'],details=m[loser]['evidence_path']))
            if result('M')==result(a)=='PASS':
                joint.append(row|dict(comparator=a,M_wall_s=m['M']['wall_s'],other_wall_s=m[a]['wall_s'],
                            M_edits=g['M']['port_changes'],other_edits=g[a]['port_changes'],
                            M_retained=g['M']['editable_rate'],other_retained=g[a]['editable_rate']))
    table(folder/'outcomes.csv',list(wide[0]),wide)
    keys=list(row)
    table(folder/'discordant.csv',keys+['comparator','passed','failed','cause','direction','details'],diff)
    table(folder/'joint.csv',keys+['comparator','M_wall_s','other_wall_s','M_edits','other_edits','M_retained','other_retained'],joint)
    for dimensions in [['component_id','task_kind','tool','property_id'],['component_id','task_kind','tool']]:
        for key in sorted(set(tuple(r[k] for k in dimensions) for r in outcomes)):
            subset=[r for r in outcomes if tuple(r[k] for k in dimensions)==key]
            values=c.defaultdict(list)
            for r in subset:values[r['property_id']].append(r['V'])
            stability.append(dict(zip(dimensions,key))|dict(distinct_packs=len(subset),L=sum(x['L'] for x in subset),V=sum(x['V'] for x in subset),
                property_equal_V=sum(statistics.mean(v) for v in values.values())/len(values),
                seeds=' '.join(sorted(set(x['seed'] for x in subset))),states=compact(c.Counter(r['state'] for r in subset))))
    table(folder/'stability.csv',list(stability[0]),stability)
    assert len({s['component_id'] for s in sched})==1
    save(folder/'component_sensitivity.json',dict(equal_component_weights=summaries,leave_m217_out='NA, no other certified component'))
    paired=[]
    for x in pairs:
        paired.append({k:v for k,v in x.items() if not k.startswith('delivery_')}|dict(delta_pp=round(100*x['delta']/x['n'],6)))
    table(folder/'paired.csv',list(paired[0]),paired)
    flow=[]
    for cpt in csv.DictReader((OUT/'inventory/components.csv').open()):
        for kind in ['repair','completion']:
            m=cpt['component_id'];t=[r for r in csv.DictReader((OUT/'protocol/tasks.csv').open()) if r['component_id']==m and r['task_kind']==kind]
            sx=[s for s in sched if s['component_id']==m and s['task_kind']==kind and s['seed']=='17']
            assert len(t)==int(cpt['unique'])
            eligible=sum(x['train_eligible']=='True' for x in t)
            assert eligible==len(sx)
            row=dict(component_id=m,task_kind=kind,raw=cpt['rows'],unique=cpt['unique'],certified=cpt['unique'] if cpt['grade']=='T' else 0,
                     certified_truth_matches=cpt['official_matches'] if cpt['grade']=='T' else 0,dual=cpt['certified_dual'],
                     within_budget=sum(x['exclusion_reason'] not in ('MODEL_X','CONSTANT_ON_MODEL','REF_OUT_OF_SCOPE') for x in t),
                     constructible=sum(bool(x['defect_or_hole']) for x in t),sufficient=eligible,representable=eligible,dispatched=len(sx),
                     eligibility_losses=compact(c.Counter(x['exclusion_reason'] for x in t if x['exclusion_reason'])))
            for a in 'MAS':
                vals=[o for o in outcomes if o['component_id']==m and o['task_kind']==kind and o['seed']=='17' and o['tool']==a]
                for label in 'LV':row[a+'_'+label]=sum(v[label] for v in vals) if vals else 'NA'
            flow.append(row)
    table(folder/'flow.csv',list(flow[0]),flow)
    return len(results)
if __name__=='__main__':
    print('receipts',rebuild(OUT,Path('vm/evaluation/runs'),OUT))
