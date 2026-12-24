"""Read-only public package audit. Python >= 3.11, no solver needed."""
import csv, json, hashlib, sys
from collections import Counter
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'protocol'))
from summarize_pairs import count

def check(cond,label):
    if not cond:raise ValueError(label)
def read(f):return json.loads((root/f).read_bytes())
def digest(f):return hashlib.file_digest((root/f).open('rb'),'sha256').hexdigest()
def rows(f):
    with (root/f).open(encoding='utf-8-sig',newline='') as h:return list(csv.DictReader(h))
def key(x):return (x['pack_id'],x['tool'])
def compact(x):return json.dumps(x,ensure_ascii=False,separators=(',',':')).encode()

def run():
    manifest={}
    for line in (root/'SHA256SUMS').read_text().splitlines():
        h,f=line.split('  ',1)
        check(f not in manifest and (root/f).resolve().is_relative_to(root) and digest(f)==h,f)
        manifest[f]=h
    check(set(manifest)=={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file() and p.name!='SHA256SUMS' and '__pycache__' not in p.parts},'inventory')
    plan=read('protocol/plan.json')
    for table in ['schedule','tasks']:check(digest('protocol/'+table+'.csv')==plan[table+'_hash'],table)
    for name,h in plan['generator'].items():check(digest('reproduce/'+name)==h,name)
    for name,h in plan['private_hashes'].items():
        if not name.endswith('pool.json'):check(digest(name)==h,name)
    check(digest('protocol/plan.json')==read('protocol/fingerprint.json')['plan_hash'],'plan')
    check(len(rows('inventory/inventory.csv'))==42 and len(rows('inventory/properties.csv'))==120,'archive')
    schedule=rows('protocol/schedule.csv')
    actual=rows('reports/results.csv')
    metrics={key(r):r for r in rows('reports/metrics.csv')}
    check(count(root/'protocol/schedule.csv',root/'reports/results.csv')==read('reports/pairs.json'),'paired table')
    check([key(x) for x in actual]==[(s['pack_id'],a) for s in schedule for a in s['tool_order']],'dispatch order')
    check(len(metrics)==len(actual)==plan['calls'],'size')
    verified={}
    for s in schedule:
        uid=s['pack_id']
        base='public_inputs/'+uid+'/'
        index=read(base+'index.json');b=read(base+'bundle.json')
        check(index==plan['inputs'][uid] and s['grade']=='T','pool')
        check(hashlib.sha256(compact(b)).hexdigest()==index['train_bundle_sha256']==s['train_bundle_sha256'],'bundle')
        check(len(b['traces'])==32 and sum(row[0] for row in b['traces'])==16,'16+16')
        check(len(set(len(l) for _,_,l in b['traces']))==1,'unequal lengths')
        check(digest(base+'input.trace')==index['ma'],'MA input')
        if 'S' in s['tool_order']:check(digest(base+'sketch.trace')==index['s'],'S input')
    for x in actual:
        rec=read(x['evidence_path']);z=metrics[key(x)]
        check(key(x)==key(rec) and rec['elapsed_ns']==round(float(x['wall_s'])*1e9),'clock')
        check(z['receipt_sha256']==rec['receipt_sha256'] and rec['delivery']==x['delivery'],'receipt')
        check(rec['input_sha256']==plan['inputs'][x['pack_id']]['s' if x['tool']=='S' else 'ma'],'input mismatch')
        check(z['exit_code']==str(rec['exit_code']),'exit')
        if rec['delivery']=='VALID':
            check(rec['train_correct']==32 and rec['shared_nodes']<=15,'common output')
            if x['tool']=='M':check(rec['certificate']['status']=='OPTIMAL' and rec['certificate']['objective']==rec['cost_vector'],'certificate')
            v=read(z['check_log'])
            check(v['check_s']==float(x['check_s']) and v['verdict']==x['equiv'],'adjudication')
            if x['equiv']=='FAIL':
                check(z['check_log']==x['counterexample_path'] and any(p.get('events') and p['candidate']!=p['reference'] for p in v['products'].values()),'counterexample')
            if x['equiv']=='PASS':
                check(set(v['products'])=={'false_accept','false_reject'} and all(not p['exists'] for p in v['products'].values()),'product')
                check(all(z['holdout_'+k]==z['true_'+k+'s'] for k in ('positive','negative')),'holdout')
        verified[key(x)]=int(x['equiv']=='PASS')
    summaries=rows('reports/summary.csv')
    for summary in summaries:
        subset=[x for x in actual if all(x[k]==summary[k] for k in ('seed','pool','tool'))]
        n,l,v=(len(subset),sum(x['delivery']=='VALID' for x in subset),sum(verified[key(x)] for x in subset))
        check((n,l,v)==tuple(int(summary[k]) for k in ('N','L','V')),'summary')
    for p in rows('reports/paired.csv'):
        keys=[s['pack_id'] for s in schedule if s['pool']==p['pool'] and s['seed']==p['seed']]
        cells=Counter((verified[k,'M'],verified[k,p['baseline']]) for k in keys)
        check([cells[x] for x in [(1,1),(1,0),(0,1),(0,0)]]==[int(p[k]) for k in ('both','only_M','only_other','neither')],'pairing')
        check(cells[1,0]-cells[0,1]==int(p['delta']),'difference')
    print('Verified',len(manifest),'hashes,',len(schedule),'packs,',len(actual),'receipts,',len(summaries),'summary rows.')
if __name__=='__main__':run()
