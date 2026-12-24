"""Third count using only the Python standard library and the adjudicated package."""
import json,csv,sys,hashlib,itertools,statistics,math
from pathlib import Path
from collections import Counter,defaultdict
root=Path(sys.argv[1]).resolve()
def read(f):return json.loads((root/f).read_bytes())
def rows(f):return list(csv.DictReader((root/f).open(encoding='utf-8-sig',newline='')))
def digest(f):return hashlib.file_digest((root/f).open('rb'),'sha256').hexdigest()
def check(x,msg):
    if not x:raise ValueError(msg)
def maps(a,cols):
    out={tuple(x[k] for k in cols):x for x in a}
    check(len(out)==len(a),'duplicate keys')
    return out
def equal(x,y):return (x=='NA') if y is None else math.isclose(float(x),y,abs_tol=1e-8)
def rate(a,b):return a/b if b else None

def main():
    design=read('protocol/plan.json')
    origin=set(design['imported'])
    jobs=rows('protocol/schedule.csv')
    obs=rows('reports/results.csv')
    keys=[(s['pack_id'],t) for s in jobs for t in s['tool_order']]
    packs=maps(jobs,['pack_id'])
    actual=maps(obs,['pack_id','tool'])
    receipts=read('protocol/official-terminal.json')
    check(len(receipts)==design['calls']==len(keys) and keys==list(actual),'universe')
    for i,(r,key) in enumerate(zip(receipts,keys)):
        s=packs[key[:1]];o=actual[key]
        check(s['grade']==design['grades'][s['component_id']]=='T','qualification')
        check((r['id'],r['tool'])==key and r['ordinal']==i+1,'order')
        check(r['uid']==3000+i and r['end_ns']-r['start_ns']==r['elapsed_ns'],'clock')
        check(not i or r['start_ns']>=receipts[i-1]['end_ns'],'overlap')
        d=read(o['evidence_path'])
        check(d['receipt_sha256']==r['sha256'] and d['elapsed_ns']==r['elapsed_ns'],'receipt')
        check(not r['deadline'] or o['delivery']=='TIMEOUT','killed')
        check(o['equiv']=='NA' if o['delivery']!='VALID' else
              not r['deadline'] and r['elapsed_ns']<180000000000 and o['equiv'] in ['PASS','FAIL','UNKNOWN'],'validity')
        if o['delivery']=='VALID':
            proof=read('validation/'+hashlib.sha256(json.dumps(['blind',*key],separators=(',',':')).encode()).hexdigest()[:24]+'.json')
            yes=any(p['exists'] for p in proof['products'].values())
            result='FAIL' if yes else 'PASS' if sorted(proof['products'])==['false_accept','false_reject'] else 'UNKNOWN'
            check(o['equiv']==result and (result=='UNKNOWN' or float(o['check_s'])<=60),'model')
    def choose(row):
        return [s for s in jobs if s['seed']==row['seed'] and s['pool']==row['pool'] and
            row['component'] in ('ALL',s['component_id']) and
            (row['cohort']=='all' or (s['pack_id'] in origin)==(row['cohort']=='original'))]
    strata=rows('reports/strata.csv')
    for r in strata:
        group=[actual[s['pack_id'],r['tool']] for s in choose(r)]
        c=Counter(x['equiv'] for x in group)
        n=len(group);v=c['PASS'];l=n-c['NA']
        check([int(r[k]) for k in ('N','L','V','model_FAIL','UNKNOWN')]==[n,l,v,c['FAIL'],c['UNKNOWN']],'scores')
        for name,num,den in [('V_L',v,l),('L_N',l,n),('V_N',v,n)]:check(equal(r[name],rate(num,den)),name)
        check(n-l==sum(int(r[k]) for k in ('timeout','OOM','SOE','translation','over_budget','other')),'error partition')
    contrasts=rows('reports/contrasts.csv')
    for r in contrasts:
        cells=[0]*4;times=[]
        for s in choose(r):
            a,b=(actual[s['pack_id'],r[k]] for k in ['left','right'])
            if r['filter']!='none':
                opp=a if a['tool']=='A' else b
                witness=read(opp['evidence_path'])
                if witness['delivery']=='SOE' or witness['stage'] in ('NO_QUERY','STARTUP'):continue
            j=2*(a['equiv']!='PASS')+(b['equiv']!='PASS')
            cells[j]+=1
            if j==0:times.append((float(a['wall_s']),float(b['wall_s'])))
        check([int(r[k]) for k in ('both','left_only','right_only','neither')]==cells,'pairing')
        delta=cells[1]-cells[2]
        check(sum(cells)==int(r['N']) and delta==int(r['net']) and equal(r['delta_pp'],rate(100*delta,sum(cells))),'net')
        gm=math.exp(sum(math.log(y)-math.log(x) for x,y in times)/len(times)) if times else None
        check(equal(r['other_over_left'],gm),'time ratio')
    weights=rows('reports/component_sensitivity.csv')
    for r in weights:
        scores=defaultdict(lambda:defaultdict(list))
        for s in choose(r|dict(component='ALL')):
            if s['component_id']==r['omitted']:continue
            scores[s['component_id']][s['property_id']].append(actual[s['pack_id'],r['tool']]['equiv']=='PASS')
        a=[statistics.mean(statistics.mean(x) for x in by.values()) for by in scores.values()]
        check(len(a)==int(r['systems']) and equal(r['mean_V_N'],statistics.mean(a) if a else None),'component mean')
    runs=read('reports/mechanisms.json')
    check({x['pack_id'] for x in runs}=={s['pack_id'] for s in jobs if s['task_kind']=='repair'},'mechanism coverage')
    historical={r['pack']:r for r in read('diagnosis/recalc.json')['repair']}
    for x in runs:
        key=x['pack_id'],'M'
        if x['status']!='VALID':continue
        d=read(actual[key]['evidence_path'])
        check(x['ASK_starts']==d['certificate']['calls'],'ask')
        if key[0] in historical:check(d['cost_vector']==historical[key[0]]['optimal_training_score'],'independent training optimum')
        for row in x['queries']:
            b=row['query']['layer']
            if b and row['score']:
                v,e=row['score']
                check(e>=b['minimum'] and v>=b['t'] and (b['cap'] is None or e<=b['cap']),'conditional bound')
    group={}
    for name,subset in [('original',origin),('additional',set(s['pack_id'] for s in jobs)-origin)]:
        selected=[s for s in jobs if s['pack_id'] in subset]
        r=[o for o in obs if o['pack_id'] in subset]
        group[name]=dict(systems=len({s['component_id'] for s in selected}),properties=len({(s['component_id'],s['property_id']) for s in selected}),
            packs=len(selected),calls=len(r),legal=sum(o['delivery']=='VALID' for o in r),passed=sum(o['equiv']=='PASS' for o in r))
    print(json.dumps(dict(checked=len(keys),counts=group,strata=len(strata),contrasts=len(contrasts),weights=len(weights),
        delivery=Counter(x['delivery'] for x in obs),equivalence=Counter(x['equiv'] for x in obs),
        per_tool={a:dict(legal=sum(r['delivery']=='VALID' for r in obs if r['tool']==a),passed=sum(r['equiv']=='PASS' for r in obs if r['tool']==a)) for a in sorted(set(x['tool'] for x in obs))}),indent=2))
if __name__=='__main__':main()
