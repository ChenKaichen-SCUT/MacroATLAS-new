"""Reproduce the two tables without importing or invoking any solver."""
import sys,os,csv,json,time,argparse,subprocess as sp,hashlib,statistics,collections,tempfile
from pathlib import Path
from derive import load,sha,need,digest,ROOT,minimal,BUDGET

def write_csv(p,rows,cols=None):
    with p.open('x',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=cols or list(rows[0]),lineterminator='\n')
        w.writeheader(); w.writerows(rows)

def rows(p): return list(csv.DictReader(p.open(encoding='utf-8-sig')))
def artifact(t,folder,stored,prior,quick):
    idx=load(folder/'index.json'); assessed=folder/'assessment.json'
    need(idx['original_sha256']==t['original_sha256'] and idx['task_id']==t['task_id'],'input identity')
    need(sha(assessed)==idx['assessment_sha256'],'assessment digest')
    record=load(assessed)['row']; need(digest(record)==idx['row_sha256'],'row digest')
    need(all(record[k]==x for k,x in t.items()),'row id')
    actual='archive' in idx
    need(actual==(prior is None or minimal(prior) is not None),'dispatch eligibility')
    if actual:
        starter=load(folder/'STARTED'); receipt=load(folder/'receipt.json')
        pid=load(folder/'pid.json')
        need(starter['slot']==t==receipt['slot'] and receipt['token']==starter['token']==pid['token']==idx['token'],'token mismatch')
        need(sha(folder/'STARTED')==idx['started_sha256'] and sha(folder/'receipt.json')==idx['receipt_sha256'],'receipt digest')
        need(all(receipt[k]==x for k,x in pid.items()) and receipt['argv']==starter['argv'],'dispatch binding')
        need(receipt['cleanup_ns']>=receipt['exit_ns']>=receipt['end_ns']>receipt['start_ns'],'timestamp order')
        if stored:
            previous=stored[-1]
            if receipt['boot_id']==previous['boot_id']: need(previous['cleanup_ns']<=receipt['start_ns'],'overlap')
            else: need(previous['utc_ns']+previous['cleanup_ns']-previous['start_ns']<=receipt['utc_ns'],'cross-boot overlap')
        stored.append(receipt)
    else: need(not (folder/'STARTED').exists(),'unexpected start')
    if quick: return record
    with tempfile.TemporaryDirectory() as tmp:
        data=Path(tmp)
        if actual:
            package=idx['archive']; p=folder/package['file']
            need(p.stat().st_size==package['bytes'] and sha(p)==package['sha256'],'archive hash')
            sp.run(['tar','--zstd','-xf',str(p),'-C',tmp,'--no-same-owner'],check=True)
            files=load(data/'manifest.json')
            need(sha(data/'manifest.json')==package['manifest'] and len(files)==package['files'],'file list')
            need(load(data/'receipt.json')==receipt and load(data/'pid.json')==pid,'archived receipt')
            need({str(x.relative_to(data)):sha(x) for x in data.rglob('*') if x.is_file() and x!=data/'manifest.json'}==files,'archived payload')
        request=dict(mode='learning' if prior is None else 'judgment',t=t,prior=prior,base=tmp if actual else None)
        r=json.loads(sp.check_output([sys.executable,'-B',str(ROOT/'review/observe.py')],input=json.dumps(request).encode()))
        need(record==r['row'],('rederived row',t))
        want=load(assessed)['detail']
        for k in ('reads','imports'): want.pop(k); r['detail'].pop(k)
        need(want==r['detail'],('concrete evidence',t))
    return record

def cost(r):
    return r['protocol_ok'] and r['delivered'] and r['source_valid'] and r['report_ok']
def tables(runs,checks):
    byslot={r['slot_id']:r for r in runs}
    m={r['task_id']:r for r in runs if r['tool']=='M'}
    status='NO_CLAIM INVALID_WITNESS VALUE_MISMATCH FEASIBLE_ONLY OPT_CONFIRMED BETTER_FOUND UNSAT_CONFIRMED FALSE_UNSAT UNRESOLVED'.split()
    a=[]; b=[]; pairs=[]; rates=[]
    for track in ('plain','constrained','all'):
        group=[x for x in checks if track=='all' or byslot[x['m_slot']]['track']==track]
        mr=[byslot[x['m_slot']] for x in group]
        counts=collections.Counter(y['rq1_status'] for y in group)
        answer=dict(track=track,N=len(group),protocol_issues=sum(not y['protocol_ok'] for y in mr),
                    M_delivered=sum(y['delivered'] for y in mr),M_source_valid=sum(y['source_valid'] is True for y in mr),
                    M_claim_optimal=sum(y['claim']=='OPTIMAL' for y in mr),M_claim_unsat=sum(y['claim']=='UNSAT' for y in mr),
                    SMT_checks=sum(y['check_count'] for y in group),**{s:counts[s] for s in status})
        a.append(answer)
        def frac(n,d): return str(n)+'/'+str(d) if d else 'NA'
        rates.append(dict(track=track,valid_per_delivery=frac(answer['M_source_valid'],answer['M_delivered']),
                  confirmed_per_claim=frac(counts['OPT_CONFIRMED'],answer['M_claim_optimal']),confirmed_per_all=frac(counts['OPT_CONFIRMED'],len(group))))
        if track=='all': continue
        for tool in ('MAF' if track=='plain' else 'MAFS'):
            section=[y for y in runs if y['track']==track and y['tool']==tool]
            valid=[y for y in section if cost(y)]
            hits=[y for y in valid if y['expected_hit']]
            issues=sum(not y['protocol_ok'] for y in section)
            def avg(results):
                return '%.9f'%((BUDGET*(len(section)-len(results))+sum(y['wall_ns'] for y in results))/len(section)/1e9)
            paired=not issues and not answer['protocol_issues'] and tool!='M'
            expected=not issues and track=='constrained'
            ratios=[]
            for entry in valid:
                base=m[entry['task_id']]
                if paired and cost(base):
                    ratio=entry['wall_ns']/base['wall_ns']; ratios.append(ratio)
                    pairs.append(dict(track=track,baseline=tool,task_id=entry['task_id'],M=base['slot_id'],other=entry['slot_id'],ratio=ratio))
            b.append(dict(track=track,tool=tool,N=len(section),started=sum(y['started'] for y in section),protocol_issues=issues,
                      Solved='NA' if issues else len(valid),Avg180_s='NA' if issues else avg(valid),
                      jointly_solved_vs_M=len(ratios) if paired else 'NA',
                      median_baseline_over_M='%.9f'%statistics.median(ratios) if ratios else 'NA',
                      ExpectedSolved=len(hits) if expected else 'NA',ExpectedAvg180_s=avg(hits) if expected else 'NA'))
    return a,b,pairs,rates
def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('archive',type=Path); cli.add_argument('out',type=Path)
    cli.add_argument('--from-indices',action='store_true')
    opt=cli.parse_args(); folder=opt.archive.resolve(); dest=opt.out.resolve(); dest.mkdir(exist_ok=True,parents=True)
    records=[]; learn=[]; oracle=[]; byid={}
    for t in rows(ROOT/'plan/slots.csv'):
        r=artifact(t,folder/'raw'/t['slot_id'],records,None,opt.from_indices)
        learn.append(r); byid[r['slot_id']]=r
    for t in rows(ROOT/'plan/rq1.csv'):
        oracle.append(artifact(t,folder/'checks'/t['check_id'],records,byid[t['m_slot']],opt.from_indices))
    n=len(records); need(n==len({x['token'] for x in records}) and n==2007+sum(x['answer']!='NOT_RUN' for x in oracle),'unique dispatches')
    need(len(list((folder/'raw').glob('*/STARTED')))==2007 and len(list((folder/'checks').glob('*/STARTED')))==n-2007,'unplanned start')
    for label,series in [('runs',learn),('rq1',oracle)]:
        with (dest/(label+'.jsonl')).open('x') as f:
            for x in series: print(json.dumps(x,separators=(',',':'),sort_keys=True),file=f)
    a,b,pairs,rates=tables(learn,oracle)
    write_csv(dest/'rq1.csv',a); write_csv(dest/'rq2.csv',b); write_csv(dest/'fractions.csv',rates)
    write_csv(dest/'paired.csv',pairs,['track','baseline','task_id','M','other','ratio'])
    exceptions=[]
    for row in learn:
        if not cost(row) or row['expected_hit'] is False:
            exceptions.append(dict(id=row['slot_id'],task_id=row['task_id'],tool=row['tool'],state=row['termination'],
               reason=row['validation_reason'] or ('expected miss' if row['expected_hit'] is False else ''),evidence=row['evidence']))
    for row in oracle:
        if row['rq1_status'] not in ('OPT_CONFIRMED','UNSAT_CONFIRMED'):
            exceptions.append(dict(id=row['check_id'],task_id=row['task_id'],tool='RQ1',state=row['rq1_status'],reason=row['reason'],evidence=row['evidence']))
    write_csv(dest/'exceptions.csv',exceptions,['id','task_id','tool','state','reason','evidence'])
    stats=dict(learning=len(learn),oracle_dispatches=n-2007,unique_tokens=n,check_calls=sum(x['check_count'] for x in oracle),
               full_replay=not opt.from_indices,protocol_issues=sum(not r['protocol_ok'] for r in learn),overlaps=0)
    (dest/'audit.json').write_text(json.dumps(stats,indent=2)+'\n')
    cp=sp.run([sys.executable,'-B',str(ROOT/'audit_ledgers.py'),'--runs',str(dest/'runs.jsonl'),'--rq1',str(dest/'rq1.jsonl'),'--out',str(dest/'kit-audit')])
    for table in ['rq1.csv','rq2.csv']: need((dest/table).read_bytes()==(dest/'kit-audit'/table).read_bytes(),'different totals '+table)
    if not opt.from_indices:
        for file in ['rq1.csv','rq2.csv','runs.jsonl','rq1.jsonl','exceptions.csv','paired.csv','fractions.csv']:
            need(sha(folder/'review'/file)==sha(dest/file),'different replay '+file)
    print(stats)
    sys.exit(cp.returncode)
if __name__=='__main__': main()
