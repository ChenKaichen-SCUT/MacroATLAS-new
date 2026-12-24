"""Execution ledger from the original phase outputs, not a dispatcher."""
from pathlib import Path
import json,csv
def read(p):return json.loads(Path(p).read_bytes())
def command(phase,cmd,code=0):
    return dict(phase=phase,command=cmd,exit=code)
cmd=[]
for phase,lines in {
 'G0':['sha256sum -c SHA256SUMS [KIT and E1]','python3 -B reproduce/verify_public.py [E1]',
       'python3 -B $KIT/regression/check_rq4.py $OLD','diff -u $KIT/regression/recalc.json recalc.json',
       'python3 -B $KIT/inspect_v1.py $OLD/rq4 $PRIVATE','python3 -B $KIT/verify_schedule.py $OLD/rq4 --post',
       'python3 -B $KIT/bound_laws.py','diff -u $KIT/laws_expected.json laws.json',
       'historical receipt comparison and external verification from old M','E1 Spot products with explicit lasso evaluation'],
 'G1':['git commit [S 8cc9df1]','git commit [O d2ddf55]','git commit [P 73d8619]'],
 'G2':['independent pre-production source enumeration and rejection controls','python3 -B m_history.py --sessions',
       'python3 -B more_sessions.py --sessions','python3 -B mechanism.py',
       'bash runner/guest.sh diagnostic','bash launcher/guest.sh adjusted','python3 -B front.py',
       'java -Xms512m -Xmx4g -Xss16m -XX:MaxJavaStackTraceDepth=12000 -cp .:A/bin/Atlas.jar Front front/228-6-32-0 orig',
       'python3 -B native.py','python3 -B inspect_paths.py','python3 -B revalidate.py',
       'python3 -B evidence.py','python3 -B finish_history.py'],
 'G3':['git commit [integrate 435bfe0]','python -B dry.py test','git commit [candidate 1169722]'],
 'G4':['git archive $REV','python -B review.py','javac -cp lib/AlloyMax-1.0.3.jar -d target/classes scripts/ReleaseSolver.java',
       'python -B tests/closure/check_retention.py ../B $REV','git archive $REV [fresh C]','sh scripts/build.sh',
       'python -B tests/closure/check_retention.py ../C-new','python -B tests/closure/check_retention.py ../C-unseen $REV',
       'python -B tests/closure/retention_controls.py ../C-new','bash $DRIVER/python_env.sh',
       'bash $DRIVER/prepare.sh $M_REPO $A_REPO $S_REPO','python3 -B $KIT/verify_schedule.py out',
       'git commit [preregistration 6852efd]'],
 'G5':['bash $DRIVER/guest.sh official'],
 'G6':['bash $DRIVER/assess.sh','env/bin/python -B $DRIVER/replay.py [within assess]',
       'env/bin/python -B $DRIVER/replay_models.py out [within assess]','python3 -B $KIT/verify_schedule.py out --post',
       'env/bin/python -B open_regions.py','env/bin/python -B $DRIVER/publish.py $PUBLIC','python3 -B validation/audit_final.py $PUBLIC',
       'python3 -B $PUBLIC/reproduce/verify_public.py']
}.items():
    for line in lines:cmd.append(command(phase,line))
runs={}
for tag in ['official','check','diagnostic','adjusted']:
    path=Path('vm') if tag in ('official','check') else Path('../probes/vm')
    series=[]
    for d in (path/tag/'runs').iterdir():
        if d.is_dir():
            r=read(d/'receipt.json')
            series.append({k:r[k] for k in ('id','tool','uid','argv','exit_code','deadline','elapsed_ns','sha256')})
    runs[tag]=sorted(series,key=lambda x:x['uid'])
assert len(runs['official'])==len(read('batch/calls.json')['calls'])
print(json.dumps(dict(scope='phase commands normalized to variables. Outer successes include individual failures and timeouts. Details of nested preflight and formal commands follow.',
    phases=cmd,invocations=runs,frontend=read('../probes/review/front.json'),
    nonfinal_checks=['G3a detected an aliasing bug in the independent replay test, corrected in 435bfe0',
      'a one-nanosecond change within a valid interval is not evidence of corruption, replaced by an out-of-window mutation',
      'a disposable fault fixture reused a directory name, corrected before freeze',
      'cross-run comparison of clock-bearing parent digests replaced by verifying each chain with its own checked time',
      'audit_final needs the public diagnosis tree and was repeated on the packaged data after a private-directory path check']),
    ensure_ascii=False,indent=2))
