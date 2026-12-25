"""Blind jobs have fresh random IDs. Neither the job nor sandbox contains the tool."""
from binding import *
from judge import judge
import os,secrets,subprocess as sp,sys
from pathlib import Path
def isolated(job):
    cmd=['bwrap','--unshare-all','--new-session','--die-with-parent','--clearenv','--ro-bind','/usr','/usr','--symlink','usr/bin','/bin','--symlink','usr/lib','/lib',
         '--symlink','usr/lib64','/lib64','--proc','/proc','--dev','/dev','--tmpfs','/tmp','--dir','/exp','--chdir','/exp',
         '--ro-bind','env','/env','--setenv','PATH','/env/bin:/usr/bin','--setenv','PYTHONHASHSEED','0','--setenv','LANG','C.UTF-8']
    for f in ['experiment/'+f+'.py' for f in ['domain','oracle','structure','linux_review']]+['kit/anchors/linux.json','upstream/RERS_LTL','upstream/dot','upstream/linux','upstream/snapshots']:
        cmd+=['--ro-bind',f,'/exp/'+f]
    r=sp.run(cmd+['python3','-B','experiment/domain.py'],input=enc(job),capture_output=True)
    assert not r.returncode,r.stderr
    return json.loads(r.stdout)
def main():
    folder=Path('blind');folder.mkdir(exist_ok=True)
    for name in ('candidates','jobs','answers','evidence'):(folder/name).mkdir(exist_ok=True)
    binding=folder/'mapping.json';sealed=folder/'candidates.json'
    if not sealed.exists():
        assert not any((folder/'jobs').iterdir())
        allraw=list(collect())
        record=[];mapping={}
        for r,z,d,receipt in allraw:
            k=r['slot'];t,b=context(r,z);p=folder/'candidates'/k
            if not p.exists():write(p,judge(d,b,t))
            m=load(p);record.append([k,sha(d/'receipt.json'),sha(p)])
            if m['delivery']=='LEGAL':
                code=secrets.token_hex(16)
                mapping[k]=code
                write(folder/'jobs'/code,hide(t,b,z,m))
        write(binding,mapping);write(sealed,dict(binding=sha(binding),record=record,jobs={k:sha(folder/'jobs'/k) for k in mapping.values()}))
    meta=load(sealed);assert sha(binding)==meta['binding']
    for code,h in sorted(meta['jobs'].items()):
        p=folder/'jobs'/code;q=folder/'answers'/code
        assert h==sha(p)
        if not q.exists():
            marker=folder/'answers'/(code+'.started')
            if marker.exists():raise RuntimeError('interruption during blind check '+code)
            write(marker,dict(commit=sha(sealed),job=h))
            write(q,isolated(load(p)))
    locked=folder/'sealed.json'
    outputs={k:sha(folder/'answers'/k) for k in meta['jobs']}
    if not locked.exists():write(locked,dict(candidate_sha=sha(sealed),answers=outputs))
    assert load(locked)==dict(candidate_sha=sha(sealed),answers=outputs)
    # The junction between tool identity and verdict is first read here.
    ids=load(binding);rows=[]
    for (r,z,d,rec),(slot,receipt,guess) in zip(collect(),meta['record'],strict=True):
        assert r['slot']==slot and receipt==sha(d/'receipt.json') and guess==sha(folder/'candidates'/slot)
        m=load(folder/'candidates'/slot);id0=ids.get(slot)
        ev=folder/'evidence'/slot
        index=dict(slot=slot,raw=receipt,delivery=guess,blind=id0,queries=meta['jobs'].get(id0),reply=outputs.get(id0),data=z['data_proof_sha'])
        if not ev.exists():write(ev,index)
        assert load(ev)==index
        a=b=v='NA'
        if m['delivery']=='LEGAL':
            result=load(folder/'answers'/id0);v=result['verdict']
            a,b=(result['directions'][k]['status'] for k in ['false_accept','false_reject'])
        rows.append(dict(slot=slot,input_sha=rec['input_sha'],receipt_sha=receipt,elapsed_ns=rec['elapsed_ns'],delivery=m['delivery'],
                       false_accept=a,false_reject=b,verdict=v,evidence_sha=sha(ev)))
    Path('review').mkdir(exist_ok=True)
    jsonl('review/results.jsonl',rows)
    print('sealed before join',sha(locked),'rows',len(rows))
if __name__=='__main__':main()
