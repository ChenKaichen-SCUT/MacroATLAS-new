"""Local final gate. Validate archive replay, frozen sources, exposed summaries and untouched worktrees."""
from pathlib import Path
from validate import obj,sha,write,records,readcsv,require
from compare_light import compare
import sys,shutil,json,subprocess as sp,datetime
def git(d,*args):return sp.check_output(['git','-C',str(d),*args]).decode().strip()
home=Path.cwd()
public=Path('github/rq3')
c=obj(Path('review/checks.json'))
replay=obj(Path('recomputed/recomputation.json'))
g0=obj(Path('exp/plan/g0.json'))
v=Path('review');freeze=obj(Path('exp/freeze.json'))
obs={}
for path,h in g0['paper'].items():obs[Path(path).as_posix()]=sha(Path(path))==h
gitcheck={name:dict(head=git(path,'rev-parse','HEAD'),clean=not git(path,'status','--porcelain','--untracked-files=no')) for name,path in
          [('main','../implementation'),('rq1-rq2','../rq12/github'),('rq4','../rq4-work/github'),('rq4-diagnosis','../diagnosis/github'),('rq4-rers-linux','../rers-linux/github')]}
expected={'main':g0['production']}|{k.split()[0].split('/')[1]:k.split()[1] for k in g0['branches'] if not k.startswith('results/rq3 ')}
source_ok=all(x['head']==expected[k] and x['clean'] for k,x in gitcheck.items())
source_ok=source_ok and git('github','rev-parse','--abbrev-ref','HEAD')=='results/rq3'
for ln in Path('exp/frozen.sha256').read_text().splitlines():
    h,k=ln.split('  ',1)
    require(sha(Path('exp',k))==h,k)
    if not k.startswith(('trees/','inputs/')) and k not in ['SHA256SUMS','README.md']:require(sha(public/k)==h,k)
for key in replay['expected']:
    require(sha(Path('review0',key))==replay['expected'][key] and sha(Path('recomputed',key))==replay['observed'][key],key)
for p in Path('corrected').iterdir():
    if p.is_file():require(sha(p)==sha(v/p.name),'indexed copy '+p.name)
compare(v,public/'review')
compare(v,Path('light-check'))
staged=git('github','diff','--name-only',g0['production'],'HEAD').splitlines()
require(all(x.startswith('rq3/') for x in staged),'source tree changes')
proof_time=git('github','show','-s','--format=%cI',freeze['proof_commit'])
is_before=datetime.datetime.fromisoformat(proof_time)<datetime.datetime.fromisoformat(c['chronology'][1])
expected_sources={k:dict(head=val,clean=True) for k,val in expected.items()}
out={}
def gate(k,want,got,where):
    out[k]=dict(expected=want,observed=got,status='PASS' if got==want else 'FAIL',evidence=where)
gate('G0_inputs',dict(paths=623,blobs=621,tracks=dict(plain=485,constrained=138),objectives=dict(minE=603,maxR_minE=20),raw_match=623),
      {k:c[k] for k in ['paths','blobs','tracks','objectives']}|dict(raw_match=sum(sha(Path('exp/inputs',x['task_id'],'original.trace'))==x['original_sha256'] for x in readcsv(Path('exp/plan/tasks.csv')))),['plan/tasks.csv','plan/inventory.json','plan/verified.txt','review/checks.json'])
gate('G1_G2_proofs_and_sources',dict(proof_precedes_edits=True,rules=26,function_map=True,diff=dict(FULL=[],BASE=['method/release/search.py'],A_ONLY=['method/release/search.py']),source_ok=True,paper_changed=0,branches=expected_sources),
     dict(proof_precedes_edits=is_before and c['chronology']==sorted(c['chronology']),rules=c['rule_rows'],function_map=c['functions']>0,
          diff=c['trees'],source_ok=source_ok,paper_changed=sum(not x for x in obs.values()),branches=gitcheck),['proof/G1.json','proof/map.tsv','proof/locations.tsv','proof/flow.md','plan/g0.json','plan/g2.json','variants/whitelist.json'])
gate('G3_unique_dispatch',dict(started=1869,ended=1869,seals=1869,receipts=1869,indices=1869,unique_pairs=1869,unique_tokens=1869,overlap=0,unclean=0,arms=dict(BASE=623,A_ONLY=623,FULL=623),slots_by_track=dict(plain=1455,constrained=414),extra=0,missing=0,other_tools=0),
     {k:c[k] for k in ['started','ended','seals','receipts','indices','unique_pairs','unique_tokens','overlap','unclean','arms','slots_by_track']}|
       dict(extra=c['started']-c['unique_pairs'],missing=len(freeze['slots'])-c['unique_pairs'],other_tools=sum(x['tool']!='M' for x in records(v/'runs.jsonl'))),
     ['plan/slots.csv','driver/batch.py','review/checks.json','local formal.log, ledger/BATCH, ledger/LEARNING_CLOSED, ledger/raw/*/{STARTED,pid.json,receipt.json,index.json}'])
rq2=obj(Path('exp/plan/rq2-machine.json'))
gate('G3_environment',dict(protocol=1869,boots=1,resources=[dict(cpu=True,MHz=rq2['guest_mhz'],jvm=True,kernel=True,ubuntu=True,
      memory_kib=rq2['preflight_memtotal_kib'],vcpus=rq2['vcpus'],python='Python 3.12.3',mounted=True,no_swap=True)],manifest=sha(Path('exp/frozen.sha256'))),
     {k:c[k] for k in ['protocol','boots','resources','manifest']},['plan/rq2-machine.json','driver/machine.py','plan/g2.json','local ledger/session, review/archives.csv','review/checks.json'])
runs=records(v/'runs.jsonl')
opt=sum(r['native_status']=='OPTIMAL' for r in runs)
gate('G4_graphs_and_claims',dict(verified=opt,source_and_report=opt,issues=0,conflicts=0,false_claims=0,untraced_stops=0,unverified_unsat=0),
     dict(verified=c['verified_claims'],source_and_report=c['graph_and_report'],issues=c['issues'],conflicts=c['conflicts'],
          false_claims=sum(not r['success'] and r['claim']!='NONE' for r in runs),untraced_stops=sum(r['success'] and r['stop'] not in ['BOUND','EMPTY'] for r in runs),
          unverified_unsat=sum(r['claim']=='UNSAT' and r['proof_audit']!='closed' for r in runs)),
     ['audit/concrete/check.py','audit/decisions.py','review/checks.json','review/cross.json','review/runs.jsonl','review/issues.json'])
gate('G4_ablation_and_counters',dict(issues=0,static=623,first=623,open_ASK=c['terminations']['TIMEOUT'],completed=c['counters']['actualCalls']-c['terminations']['TIMEOUT'],
      verified=c['counters']['completedCalls'],partial_disclosed=c['terminations']['TIMEOUT'],failures=c['started']-opt),
     dict(issues=c['issues'],static=c['comparisons']['same_static'],first=c['comparisons']['same_first'],open_ASK=c['open_sent'],completed=c['counters']['completedCalls'],
          verified=c['counters']['verifiedCalls'],partial_disclosed=sum(bool(x['evidence_limit']) for x in runs),failures=c['exceptions']),
     ['audit/decisions.py','audit/wire.py','audit/sessions.py','proof/flow.md','review/steps.jsonl','review/exceptions.csv','local review/queries.jsonl'])
gate('G5_coverage',dict(pairs=623,summary=9,contrasts=6,mechanisms=6,groups=['all','constrained','plain'],unpaired=0),
     {k:c[k] for k in ['pairs','summary','contrasts','mechanisms']}|dict(groups=sorted({x['track'] for x in readcsv(v/'summary.csv')}),unpaired=sum(int(x['N'])-sum(int(x[k]) for k in ('N00','N01','N10','N11')) for x in readcsv(v/'contrasts.csv'))),
     ['review/pairs.csv','review/summary.csv','review/contrasts.csv','review/mechanisms.csv','review/work.csv','review/common_m.csv','review/REPORT.md'])
gate('G6_archive_recomputation',dict(archive_checksums=True,identical=True,matching_files=len(replay['expected']),normalized_queries=True,light_tables=True),
     dict(archive_checksums=replay['archive_members']==len(Path('archive-check/SHA256SUMS').read_bytes().splitlines()),
          identical=replay['identical'],matching_files=sum(replay['observed'].get(k)==h for k,h in replay['expected'].items()),
          normalized_queries=sha(Path('corrected/queries.jsonl'))==sha(v/'queries.jsonl'),light_tables=all(sha(Path('light-check')/p)==sha(v/p) for p in ['summary.csv','contrasts.csv','mechanisms.csv','pairs.csv'])),
     ['recomputation.json','review/link-check.json','post/recompute.py','post/compare_light.py','REPRODUCING.md','local RQ3-evidence.tar.zst.sha256'])
archive=Path('delivery/RQ3-evidence.tar.zst')
result=dict(result='COMPLETE_SCOPED' if all(t['status']=='PASS' for t in out.values()) else 'COMPLETED_WITH_ISSUES',checks=out,
        archive=dict(name=archive.name,sha256=archive.with_name(archive.name+'.sha256').read_text().split()[0],bytes=archive.stat().st_size,
                     local_index='review/archives.csv',partial_pointer_correction=obj(Path('link-check.json'))),
        limitations=['Negative answers remain conditional on SAT4J and translation','Static derivations and isolation are source-audited',
        'Timeout tails retain the last confirmed event only','Single batch, uncontrolled host dynamic frequency','Raw evidence is private'])
write(Path('acceptance.json'),result)
print(result['result'],{k:x['status'] for k,x in out.items()})
if result['result']!='COMPLETE_SCOPED':raise ValueError('unresolved acceptance gates')
