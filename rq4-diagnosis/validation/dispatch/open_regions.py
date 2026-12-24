"""Reconstruct unfinished first-prefix probes from the submitted clauses. Never make a decision."""
from pathlib import Path
import json,sys,csv,gc
sys.path.insert(0,str(Path('M/scripts').resolve()))
from audit5.certificate import (direct_bytes,read_bytes,invocation,read,normalize,allocation,
    active,ret,canonical,sha,same,encoded,construct,lines)
def reconstruct(s):
    uid=s['pack_id']
    root=Path('vm/official/runs')/(uid+'-M')
    rec=read(root/'receipt.json')
    native=root/'out/native'
    raw=(Path('out/public_inputs')/uid/'input.trace').read_bytes()
    assert sha(raw)==rec['sha256'] and raw==(native/'input.trace').read_bytes()
    envelope=direct_bytes(Path('job.trace'),raw)
    assert envelope==(native/'request.json').read_bytes()
    cmd=invocation(180000)
    same(cmd,read(native/'command.json'),'build')
    rid=sha(canonical([sha(raw),sha(envelope),cmd]))
    p=read_bytes(envelope,raw)
    p['normalized']=normalize(p)
    assert (sha(raw),sha(envelope))==(p['sourceHash'],p['requestHash'])
    a,b=allocation(p,p['B'],native)
    f=active.derive(p,a,b)
    same(active.wire(f),read(native/'target.json'),'bounds')
    f['k']=f['M']-1
    m=active.next_step(f,None)
    steps=list(native.glob('step-*'))
    assert len(steps)==1 and steps[0].name=='step-1-'+str(m)
    sd=steps[0]
    layout=active.physical(p,a,dict(m=m,step=1))
    pr=construct(p,a,layout['w'])
    c=pr.c
    goals=dict(levels=pr.levels,terms=list(pr.terms.values()))
    same(read(sd/'goals.json'),goals,'goals')
    data,n=encoded(c)
    bh=chain=sha(data)
    desc=dict(inputs=c.inputs,definitions=tuple(c.defs),assertions=c.facts)
    info=dict(requestId=rid,allocation=a,layout=layout,baseHash=bh,descriptor=sha(canonical(desc)),
              goals=sha(canonical(goals)),inputs=c.inputs)
    sid=sha(canonical(info))
    same(info|dict(sessionId=sid),read(sd/'manifest.json'),'identity')
    ev=lines(native/'events.jsonl')
    log=lines(native/'intent.jsonl')
    completed=sd/'queries.jsonl'
    done=lines(completed) if completed.is_file() and completed.stat().st_size else []
    i=j=seq=call=high=last=0
    messages=[]
    def frame(op,payload,clauses=0):
        nonlocal seq,j,i,high,chain,last,call
        seq+=1
        start=ev[i];i+=1
        if op=='ASK':call+=1
        high_now=len(c.defs)-1
        budget=start['budgetMs']
        assert budget==max(1,(180000000000-start['budgetAtNs'])//1000000)
        header=[op,rid,sid,1,m,seq,call if op=='ASK' else 0,bh,chain,high+1 if op!='ASK' else 0,
                high_now,clauses,sha(payload),budget]
        assert start['event']=='START' and start['header']==header
        assert last<=start['startedNs']<=start['budgetAtNs']<=start['atNs']
        if op=='ASK':assert start['payload'].encode()==payload
        else:
            assert start['payload']==sd.name+'/'+str(seq)+'.cnf'
            assert (native/start['payload']).read_bytes()==payload
        mark=log[j];j+=1
        assert mark==dict(event='FLUSH',op=op,seq=seq,session=sid,atNs=mark['atNs'])
        assert start['atNs']<=mark['atNs']<=rec['elapsed_ns']
        entry=dict(op=op,seq=seq,vars=high_now,clause_count=clauses,sha256=sha(payload),chain=chain,
                  start_ns=start['atNs'],flushed_ns=mark['atNs'],budget_ms=budget,reply=None)
        messages.append(entry)
        if i==len(ev):return None
        back=ev[i];i+=1
        assert back['event']=='RETURN' and back['reply']==sha((' '.join(map(str,header))+' '+str(len(payload))).encode())
        assert mark['atNs']<=back['atNs'] and start['atNs']+back['workNs']<=back['atNs']
        high=high_now;last=back['atNs']
        if op=='APPEND':chain=sha((chain+sha(payload)).encode())
        entry.update(reply=back['status'],back_ns=last,work_ns=back['workNs'])
        return back['status']
    assert frame('BEGIN',data,n)=='OK'
    del data,desc
    assert f['retention']['enabled']
    ceiling=active_ret=ret.scope_bound(f,m)
    history=[];transfer=None;cap=True;pending=None
    while j<len(log):
        q=dict(kind='CAPPED' if cap else 'REWARD',step=1,m=m,after=None,incumbent=None,locks=[],threshold=None,
               layer=ret.layer(f,m,'FEASIBLE',active_ret,cap,None))
        lit=active.predicate(pr,q,f)
        at=log[j]['atNs']
        same(log[j],dict(event='PLAN',request=rid,session=sid,seq=seq+1,query=q,hash=sha(canonical(q)),
             k=f['k'],atNs=at,action='ASK',gates=len(c.defs)-1-high,proofIds=f['proofIds']),'plan')
        assert at>=last
        last=at;j+=1
        if len(c.defs)-1>high:assert frame('APPEND',*encoded(c,high+1))=='OK'
        payload=' '.join([sha(canonical(q)),*map(str,lit)]).encode()
        reply=frame('ASK',payload)
        messages[-1].update(query=q,assumption_count=len(lit),query_hash=sha(canonical(q)))
        if reply is None:
            pending=q
            break
        assert reply=='UNSAT'
        record=done[len(history)]
        assert record['status']==reply and record['chain']==chain and record['query']==q
        assert record['assumptions']==lit and record['checkedNs']>=last
        last=record['checkedNs']
        history.append(record)
        why=ret.transfer(f,None,1,m,sid,history)
        if why:
            transfer=why
            f=f|dict(transferred=why['bound'],proofIds=f['proofIds']+[sha(canonical(why))])
        if cap and not why:cap=False
        else:cap=True;active_ret-=1
    assert i==len(ev) and j==len(log) and len(history)==len(done) and pending
    assert rec['deadline'] and not (native/'end.json').exists()
    return dict(pack_id=uid,component=s['component_id'],property_id=s['property_id'],seed=s['seed'],
        receipt=sha((root/'receipt.json').read_bytes()),input=sha(raw),terminal='TIMEOUT',
        elapsed_ns=rec['elapsed_ns'],actual_exit=rec['exit_code'],session=sid,frames=messages,
        first_ceiling=ceiling,excluded_through=f['k'],prefix=m,capacity=f['C'],conditional_transfer=transfer,
        remaining=dict(pending=pending,remaining_upper=ret.scope_bound(f,f['C']),
            outside=active.exterior(f,m,None),no_verified_incumbent=True),
        final_worker_time='unknown',delivered=False)
out=[]
for s in csv.DictReader(open('out/protocol/schedule.csv')):
    if s['task_kind']=='repair' and read(Path('out/delivery')/(s['pack_id']+'-M.json'))['delivery']=='TIMEOUT':
        out.append(reconstruct(s))
        gc.collect()
print(json.dumps(out,indent=2))
