"""Reconstruct the frozen result ledger from the redacted evidence, with standard Python."""
import argparse, collections, csv, hashlib, io, json, math
from pathlib import Path
from statistics import mean
ROOT = Path(__file__).resolve().parents[1]
PLAN = 'c51e554a11e06807f9aef031075345d06d95bcf1756ba75cd693a6666584e588'
def encode(x):
    return json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def read(f):return (ROOT/f).read_bytes()
def rows(f):return list(csv.DictReader(io.StringIO(read(f).decode())))
def lines(f):return [json.loads(v) for v in read(f).splitlines()]
def csvbytes(rows):
    out=io.StringIO(newline='')
    w=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return out.getvalue().encode()
def rate(x,n):return x/n if n else None
def equal(actual,expected):
    if expected is None:assert actual=='NA'
    else:assert math.isclose(float(actual),expected,rel_tol=1e-8,abs_tol=1e-9),(actual,expected)
def causes(r):
    d=r['assessment']['delivery']
    flags=r['signatures']
    if r['receipt']['deadline']:return 'TIMEOUT','DEADLINE'
    if 'JVM_FATAL' in flags:
        return 'ERROR',('JVM_G1_MARK_STACK' if 'G1_MARK_STACK' in flags else 'JVM_FATAL')
    if 'JAVA_STACK' in flags:return 'SOE','STACK_OVERFLOW'
    if 'JAVA_HEAP' in flags:return 'OOM','OUT_OF_MEMORY'
    return d,d
def reconcile():
    assert __debug__
    assert sha(read('prereg/freeze.jsonl'))==PLAN
    lock=json.loads(read('prereg/committed.json'))
    assert lock['plan']==PLAN
    serial=read('verification/batch.serial').decode().splitlines()
    assert json.loads(serial[0])['image']==lock['image']
    assert f"BOOT {lock['bundle']} {PLAN} {lock['total']}" in serial
    schedule=rows('inventory/frame/slots.csv')
    assert len(schedule)==len({x['slot'] for x in schedule})==1126
    assert 'ALL_DONE 1126 0' in serial
    starts=[s.split()[1] for s in serial if s.startswith('START ')]
    done=[s.split()[1:] for s in serial if s.startswith('DONE ')]
    assert starts==[s['slot'] for s in schedule]
    inputs={(x['task'],x['arm']):x for x in json.loads(read('inventory/readback.json'))}
    assert len(inputs)==len({x['pack_sha'] for x in inputs.values()})==482
    cases={s['task']:s for s in rows('inventory/frame/tasks.csv')}
    assert len(cases)==248
    expected=rows('review/outcomes.csv')
    witness={(v['slot'],v['direction']):v['proof'] for v in rows('review/counterexamples.csv')}
    found={}
    last=0
    logical=[];terminal=[];details=[]
    for slot,z,r,(key,h),o in zip(schedule,lines('prereg/freeze.jsonl'),lines('verification/records.jsonl'),done,expected,strict=True):
        i=r['index'];m=r['assessment'];t=r['receipt'];task=slot['task'];u=inputs[task,slot['arm']]
        assert key==t['slot']==i['slot']==slot['slot']==z['slot']==o['slot'] and h==i['raw']
        assert slot['tool']==t['tool'] and all(o[k]==v for k,v in slot.items())
        assert all(cases[task][k]==o[k] for k in ('unit','property','shape','block','subset'))
        assert o['track']==cases[task]['track'][0]+('-C' if o['block']=='C' else '-R')
        assert z['action']=='RUN' and z['reason']==z['same_as']==''
        assert u['pack_sha']==z['pack_sha']==o['pack_sha'] and i['data']==z['data_proof_sha']==u['data_proof_sha']
        assert t['input_sha']==z['input_sha']==u['s' if t['tool']=='S' else 'ma']
        assert t['plan']==PLAN and t['bundle']==lock['bundle'] and t['denied']>=9+4*len(logical)
        assert last<=t['start_ns']<t['end_ns'] and t['elapsed_ns']==t['end_ns']-t['start_ns']
        assert t['deadline']==(t['elapsed_ns']>=180_000_000_000)
        last=t['end_ns']
        status=m['delivery']
        L=status=='LEGAL'
        assert L==('audit' in r)==(i['blind'] is not None)
        a=b=v='NA'
        if L:
            assert not t['deadline'] and t['exit_code']==0 and m['train_errors']==0
            if t['tool']=='M':
                assert m['native_status']=='OPTIMAL' and m['certificate'] in ('VERIFIED','CERT_UNKNOWN')
                assert m['declared']==m['cost']
            ad=r['audit']
            order=['false_reject','false_accept']
            if int(z['pack_sha'][-1],16)%2:order.reverse()
            assert ad['limit_s']==60 and ad['order']==order
            for n,k in enumerate(order,1):
                q=ad[k]
                assert q['status'] in ('EMPTY','UNKNOWN','WITNESS')
                if q['status']!='UNKNOWN':assert q['exit']==0 and q['answer_ns']<q['deadline_ns']==n*30_000_000_000
                if q['status']=='WITNESS':found[key,k]=q['witness_sha256']
            a,b=ad['false_accept']['status'],ad['false_reject']['status']
            v='FAIL' if 'WITNESS' in (a,b) else 'PASS' if a==b=='EMPTY' else 'UNKNOWN'
        result=dict(slot=key,input_sha=t['input_sha'],receipt_sha=h,elapsed_ns=t['elapsed_ns'],delivery=status,
             false_accept=a,false_reject=b,verdict=v,evidence_sha=sha(encode(i)+b'\n'))
        assert all(str(x)==o[k] for k,x in result.items())
        assert int(o['V'])==(v=='PASS') and int(o['L'])==L
        cause,reason=causes(r)
        terminal.append(dict(slot=key,arm=slot['arm'],track=o['track'],tool=t['tool'],frozen_delivery=status,
            reviewed_cause=cause,reason=reason,changed=int(status!=cause),exit_code=t['exit_code'],stdout_sha=r['log_digests']['stdout'],
            stderr_sha=r['log_digests']['stderr'],receipt_sha=h))
        logical.append(result);details.append(o)
    assert found==witness
    assert b''.join(encode(z)+b'\n' for z in logical)==read('review/results.jsonl')
    assert len({r['receipt_sha'] for r in logical})==len(schedule)
    excess=[r for r in terminal if r['changed']]
    assert all(r['frozen_delivery']!='LEGAL' and r['reviewed_cause']!='LEGAL' for r in excess)
    print('Rebuilt',len(logical),'ledger rows and',len(found),'witness links.',len(excess),'cause refinements.')
    return details,terminal
def variant(rows,z,dev):
    k=z['variant']
    if k=='all':return rows
    if k=='without_dev_shapes':return [r for r in rows if r['shape'] not in dev]
    if k=='without_annotation_flags':return [r for r in rows if r['unit'] not in ('m65','m131','m132')]
    if k.startswith('omit_'):return [r for r in rows if r['unit']!=k[5:]]
    if k=='all_three':
        codes=collections.defaultdict(set)
        for x in rows:codes[x['unit'],x['property']].add(x['block'])
        return [r for r in rows if len(codes[r['unit'],r['property']])==3]
    assert k in ['AP','AP+U','U','XCH']
    return [r for r in rows if r['block'] in k.split('+')]
def weight(g,score):
    units=collections.defaultdict(lambda:collections.defaultdict(list))
    for r in g:units[r['unit']][r['property']].append(score(r))
    return mean(mean(mean(b) for b in a.values()) for a in units.values())
def pct(a,p):
    if not a:return None
    i=(len(a)-1)*p;lo=math.floor(i)
    return a[lo]+(i-lo)*(a[math.ceil(i)]-a[lo])
def totals(data):
    dev={x['shape'] for x in rows('inventory/frame/census.csv') if x['group']=='ADAPTER_DEV'}
    index={(r['task'],r['arm'],r['tool']):r for r in data}
    assert len(index)==len(data)
    def pick(z):
        base=[r for r in data if r['tool']==z['tool'] and r['arm']==z['arm'] and r['track']==z['track'] and (z['sample']=='main' or r['subset']=='1')]
        return variant(base,z,dev)
    def M(r):return index[r['task'],r['arm'],'M']
    def V(r):return int(r['verdict']=='PASS')
    def L(r):return int(r['delivery']=='LEGAL')
    counts=rows('review/counts.csv')
    for z in counts:
        g=pick(z);n=len(g);v=sum(map(V,g));l=sum(map(L,g))
        assert n==int(z['N'])==int(z['RUN'])==int(z['planned'])
        assert not any(int(z[k]) for k in ('blocked','ALIAS','interrupted'))
        assert int(z['V'])==v and int(z['L'])==l and int(z['undelivered'])==n-l
        f=collections.Counter(r['delivery'] for r in g if not L(r))
        assert f==json.loads(z['failures'])
        for s in ['FAIL','UNKNOWN']:assert int(z[s])==sum(r['verdict']==s for r in g)
        for key,value in [('L_N',l/n),('V_N',v/n),('V_L',rate(v,l)),('upper',(v+int(z['UNKNOWN']))/n)]:equal(z[key],value)
        if z['track'][0]=='R':
            equal(z['component_V'],weight(g,V))
            equal(z['shape_V'],mean(mean(V(r) for r in g if r['shape']==s) for s in {r['shape'] for r in g}))
    for track in ('R-C','R-R','L-C','L-R'):
        assert [z for z in counts if z['track']==track and z['sample']=='main' and z['variant']=='all']==rows('review/'+track+'.csv')
    for z in rows('review/matched.csv'):
        g=pick(z);n=len(g);b=sum(V(M(r))*(1-V(r)) for r in g);c=sum(V(r)*(1-V(M(r))) for r in g)
        joint=[r for r in g if L(r)*L(M(r))]
        ts=sorted(int(r['elapsed_ns'])/int(M(r)['elapsed_ns']) for r in g if V(r)*V(M(r)))
        assert [n,len(ts),b,c,n-b-c-len(ts),b-c,len(joint),sum(V(M(r)) for r in joint),sum(map(V,joint))]==[int(z[k]) for k in ('N','both','M_only','other_only','neither','delta','joint','M_joint','other_joint')]
        equal(z['difference'],(b-c)/n)
        if z['track'][0]=='R':equal(z['component_difference'],weight(g,lambda r:V(M(r))-V(r)))
        for k,p in [('q25',.25),('median',.5),('q75',.75)]:equal(z[k],pct(ts,p))
    pairs=rows('review/pairs.csv')
    assert len(pairs)==sum(r['tool']!='M' for r in data)
    for z in pairs:
        r=index[z['task'],z['arm'],z['other']]
        assert z['M_slot']==M(r)['slot'] and z['other_slot']==r['slot']
        assert int(z['delta'])==V(M(r))-V(r)
    assert [r for r in pairs if int(r['delta'])]==rows('review/disagreements.csv')
    assert [r for r in data if not V(r)]==rows('review/failures.csv')
    print('Recomputed all four main tables,',len(counts),'group totals and',len(pairs),'pairings.')
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--export-causes',type=Path)
    opt=p.parse_args()
    data,term=reconcile()
    totals(data)
    if opt.export_causes:
        with opt.export_causes.open('xb') as out:out.write(csvbytes(term))
    else:assert csvbytes(term)==read('verification/terminal-causes.csv')
    print('Delivery',dict(collections.Counter(r['delivery'] for r in data)))
    print('Refined causes',dict(collections.Counter(r['reviewed_cause'] for r in term)))
    print('Verification',dict(collections.Counter(r['verdict'] for r in data)))
if __name__=='__main__':main()

