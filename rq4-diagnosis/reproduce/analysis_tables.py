"""Host derivation from fixed receipts only. No reader here runs inside a learner."""
from delivery import *
from recheck_programs import REVIEW
from itertools import combinations
import statistics, math

def frac(n,d):return round(n/d,9) if d else 'NA'
def avg(xs):return statistics.mean(xs) if xs else 'NA'
def summary(group):
    n=len(group)
    valid=sum(x['delivery']=='VALID' for x in group)
    passed=sum(x['equiv']=='PASS' for x in group)
    errors=c.Counter(x['delivery'] for x in group)
    return dict(N=n,L=valid,V=passed,L_N=frac(valid,n),V_N=frac(passed,n),V_L=frac(passed,valid),
                model_FAIL=sum(x['equiv']=='FAIL' for x in group),UNKNOWN=sum(x['equiv']=='UNKNOWN' for x in group),
                timeout=errors['TIMEOUT'],OOM=errors['OOM'],SOE=errors['SOE'],translation=errors['TRANSLATION_CAPACITY'],
                over_budget=errors['OVER_BUDGET'],other=sum(v for k,v in errors.items() if k not in
                ['VALID','TIMEOUT','SOE','OOM','TRANSLATION_CAPACITY','OVER_BUDGET']))

def pairing(pairs):
    n=len(pairs)
    cells=c.Counter((a['equiv']=='PASS',b['equiv']=='PASS') for a,b in pairs)
    delta=cells[1,0]-cells[0,1]
    joint=[(float(a['wall_s']),float(b['wall_s'])) for a,b in pairs if a['equiv']==b['equiv']=='PASS']
    ratios=[y/x for x,y in joint]
    return dict(N=n,both=cells[1,1],left_only=cells[1,0],right_only=cells[0,1],neither=cells[0,0],
                net=delta,delta_pp=frac(100*delta,n),joint_s=compact(joint) if joint else 'NA',
                other_over_left=(ratios[0] if len(ratios)==1 else statistics.geometric_mean(ratios) if ratios else 'NA'))

def tables(plan,sched,results):
    keys=[(x['pack_id'],t) for x in sched for t in x['tool_order']]
    assert len(keys)==len(set(keys))==len(results)==plan['calls']
    assert keys==[(r['pack_id'],r['tool']) for r in results]
    lookup={(x['pack_id'],x['tool']):x for x in results}
    for s in sched:
        assert plan['grades'][s['component_id']]==s['grade']=='T'
        for t in s['tool_order']:
            r=lookup[s['pack_id'],t]
            assert r['component_id']==s['component_id'] and r['candidate']==plan['candidate']
            assert all(r[k]==s[k] for k in ('pool','grade','seed','train_bundle_sha256'))
    strata=[];pairs=[];weights=[];single=[]
    for cohort in ('original','additional','all'):
        active=[s for s in sched if cohort=='all' or (s['pack_id'] in plan['imported'])==(cohort=='original')]
        for pool,tools in [('repair_pair','MA'),('completion_three','MAS'),('completion_pair_extra','MA')]:
            for seed in map(str,plan['seed']):
                base=[s for s in active if s['pool']==pool and s['seed']==seed]
                for component in ['ALL',*sorted(plan['grades'])]:
                    current=[s for s in base if component in ('ALL',s['component_id'])]
                    ids=[s['pack_id'] for s in current]
                    label=dict(cohort=cohort,pool=pool,seed=seed,component=component)
                    for t in tools:
                        strata.append(label|dict(tool=t)|summary([lookup[i,t] for i in ids]))
                    for left,right in combinations(tools,2):
                        group=[(lookup[i,left],lookup[i,right]) for i in ids]
                        label2=label|dict(left=left,right=right)
                        pairs.append(label2|dict(filter='none')|pairing(group))
                        if 'A' in (left,right):
                            slim=[p for p in group if p[int(right=='A')]['stage'] not in ('NO_QUERY','STARTUP') and
                                  p[int(right=='A')]['delivery']!='SOE']
                            pairs.append(label2|dict(filter='exclude_A_start_or_stack')|pairing(slim))
                        if cohort=='all' and component=='ALL':
                            for a,b in group:
                                if (a['equiv']=='PASS')!=(b['equiv']=='PASS'):
                                    win,lose=(a,b) if a['equiv']=='PASS' else (b,a)
                                    single.append(dict(pack_id=a['pack_id'],passed=win['tool'],other=lose['tool'],
                                        delivery=lose['delivery'],verdict=lose['equiv'],stage=lose['stage']))
                for t in tools:
                    vs={}
                    for m in sorted({s['component_id'] for s in base}):
                        per=c.defaultdict(list)
                        for s in base:
                            if s['component_id']==m:
                                per[s['property_id']].append(int(lookup[s['pack_id'],t]['equiv']=='PASS'))
                        vs[m]=avg([avg(v) for v in per.values()])
                    for omitted in ['NONE',*vs]:
                        values=[v for m,v in vs.items() if m!=omitted]
                        weights.append(dict(cohort=cohort,pool=pool,seed=seed,tool=t,omitted=omitted,
                                            systems=len(values),mean_V_N=avg(values)))
    return {'strata':strata,'contrasts':pairs,'component_sensitivity':weights,'single_success':single}

def trace(uid,delivery):
    root=RUN/(uid+'-M')/'out/native'
    def lines(f):
        rows=[]
        if f.is_file():
            for line in f.read_bytes().splitlines():
                try:rows.append(json.loads(line))
                except ValueError:break
        return rows
    def optional(f):
        try:return load(f)
        except (FileNotFoundError,ValueError):return {}
    result=optional(root/'result.json')
    target=optional(root/'target.json')
    journal=lines(root/'intent.jsonl')
    plans=[v for v in journal if v['event']=='PLAN']
    events=lines(root/'events.jsonl')
    starts=[v for v in events if v['event']=='START']
    asks=[v for v in starts if v['header'][0]=='ASK']
    returns=[v for v in events if v['event']=='RETURN']
    segments=[v['header'] for v in starts if v['header'][0] in ('BEGIN','APPEND')]
    questions=[]
    for d in sorted(root.glob('step-*'),key=lambda p:int(p.name.split('-')[1])):
        for v in lines(d/'queries.jsonl'):
            questions.append({k:v[k] for k in ['query','action','call','region','status','cursor','chain','checkedNs']}|
              dict(assumptions=len(v['assumptions']),score=v['candidate']['values']['objective'] if v['candidate'] else None))
    steps=[{k:v[k] for k in ['m','kBefore','kAfter','gains','locks','outside','stats','transfer','emptyProof']} for v in result.get('steps',[])]
    credited=delivery['delivery']=='VALID'
    unfinished=None
    if not credited:
        unfinished=dict(start=starts[-1]['header'] if len(starts)>len(returns) else None,
            last_plan=plans[-1] if plans else None,verified_prefixes=[x['m'] for x in steps],
            remaining='unsealed domain, pending predicate and all coverage without a completed exclusion')
    first=next((v['checkedNs'] for v in questions if v['score']),None)
    for j,row in enumerate(questions):assert row['query']==plans[j]['query']
    if credited:assert first==result['firstVerifiedNs'] and len(asks)==result['actualCalls']
    applied=[v['query']['layer'] for v in questions if v['action']=='ASK' and v['query']['layer']]
    return dict(pack_id=uid,status=delivery['delivery'],native=result.get('status'),bound=target,plans=plans,
        queries=questions,steps=steps,B07=any(x['transfer'] for x in steps),B08=sum(int(x['full'] or x['equal']) for x in applied),
        first_checked_ns=first,ASK_starts=len(asks),clauses=sum(h[11] for h in segments),
        cnf_bytes=sum(p.stat().st_size for p in root.glob('step-*/*.cnf')),
        backend_ASK_return_ns=sum(v['workNs'] for h,v in zip(starts,returns) if h['header'][0]=='ASK'),
        elapsed_ns=delivery['elapsed_ns'],open_region=unfinished)

def supplement(folder,sched,results,receipts):
    plan=load(OUT/'protocol/plan.json')
    data=[];mechanism=[];repairs=[];stages=[]
    diagnostic=load(REVIEW/'old-products.json')
    for s in sched:
        uid=s['pack_id']
        if s['task_kind']=='repair':
            b=getbundle(s)
            P=len(set(map(tuple,b['structure']['pairs'])))
            controls=[v for v in diagnostic if v['pack']==uid and v['kind']=='repair']
            conflict=bool(controls) and all(any(y['exists'] for y in x['products'].values()) for x in controls)
        for a in s['tool_order']:
            r=results[len(data)]
            d=load(receipts/r['evidence_path'])
            stage=d.get('stage',d['delivery'] if d['delivery']!='VALID' else 'MODEL_'+r['equiv'])
            if a=='A':
                stages.append(dict(pack_id=uid,stage=stage,selector=d['selector'],scopes=compact(d['scopes']),
                    backend_proved=False,terminal=d['delivery']))
            data.append(r|dict(component_id=s['component_id'],candidate=plan['candidate'],stage=stage))
            if s['task_kind']!='repair':continue
            if a=='M':mechanism.append(trace(uid,d))
            kept=d.get('cost_vector',[None])[0]
            repairs.append(dict(pack_id=uid,tool=a,seed=s['seed'],component=s['component_id'],property=s['property_id'],
                delivery=d['delivery'],model=r['equiv'],kept=kept,P=P,kept_rate=frac(kept,P) if kept!=None else 'NA',
                optimum_evidence=d.get('optimization_evidence','NA'),all_train_optima_fail=conflict if controls else 'NA',
                **{k:d.get(k,'NA') for k in ['editable_kept','editable_total','editable_rate','port_changes','new_nodes','global_edge_count']}))
    for name,rows in tables(plan,sched,data).items():
        fields=list(rows[0]) if rows else ['pack_id','passed','other','delivery','verdict','stage']
        table(folder/(name+'.csv'),fields,rows)
    for name,items in [('repair',repairs),('atlas_stages',stages)]:
        if items:table(folder/(name+'.csv'),list(items[0]),items)
    save(folder/'mechanisms.json',mechanism)
    save(folder/'use.json',dict(repairs=len(mechanism),transfers=sum(x['B07'] for x in mechanism),
        propagated=sum(x['B08']>0 for x in mechanism),asks=sum(x['ASK_starts'] for x in mechanism),
        first_capped=sum(bool(x['plans']) and x['plans'][0]['query']['kind']=='CAPPED' for x in mechanism)))
