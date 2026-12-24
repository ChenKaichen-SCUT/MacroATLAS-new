"""Second pass, fresh directory, no solver calls. Checks all external receipts and proofs."""
from reports import *
from witness import canonical,verify
from tempfile import TemporaryDirectory
import inventory

def replay():
    sched,calls=validate_frozen()
    audit={};totals=c.Counter()
    with TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        for t in calls:
            a=t['tool'];uid=t['id'];tag=uid+'-'+a
            d=RUN/tag
            receipt=rawcheck(d)
            s=sched[uid]
            r=decode(d,s,t,receipt)
            save(tmp/'delivery'/(tag+'.json'),r)
            assert hashof(r)==hashof(load(OUT/'delivery'/(tag+'.json')))
            totals['raw_receipts']+=1
            assert all(receipt[k]==v for k,v in t.items())
            if r['delivery']=='UNSAT':
                raise ValueError('A checked reference exists. Investigate '+tag)
            if r['delivery'] not in ('VALID','OVER_BUDGET'):continue
            b=getbundle(s)
            ast=tup(r['formula'])
            assert all(val(ast,word_events(v),j)==y for y,j,v in b['traces'])
            totals['training_checks']+=1
            if a!='S':
                graph=r['graph'] if a=='M' else canonical(decode_a(r['graph']),b['aps'])
                cross=verify(s,graph,r['actual_scope'])
                assert cross['objective']==r['cost_vector']
                totals['graph_checks']+=1
                if a=='M':totals['M_certificates']+=1
            req=blind_request(s,r)
            file=subject(uid,a)
            assert hashof(req)==hashof(load('blind/'+file+'.case'))
            q=load(OUT/'validation'/(file+'.json'))
            from blind import adjudicate
            repeated=adjudicate(req)
            full=repeated['products']
            if q['verdict']!='UNKNOWN':assert q['verdict']==repeated['verdict']
            for direction,p in q['products'].items():
                assert full[direction]==p,(tag,direction)
            if q['verdict']=='PASS':assert not any(x['exists'] for x in full.values())
            totals['model_replays']+=1
            audit[file]=dict(request_sha256=fhash('blind/'+file+'.case'),product_hash=hashof(full),
                            adjudication_hash=fhash(OUT/'validation'/(file+'.json')))
        rebuild(tmp,OUT/'validation',tmp)
        for p in sorted((OUT/'reports').glob('*')):
            if p.name=='replay.json':continue
            if p.suffix in ['.csv','.json']:
                assert p.read_bytes()==(tmp/'reports'/p.name).read_bytes(),p
                totals['recomputed_reports']+=1
        for name in ['protocol','private','public_inputs']:
            (tmp/name).symlink_to((OUT/name).resolve(),target_is_directory=True)
        inventory.OUT=tmp
        inventory.audit()
        inventory.audit_words()
        for p in sorted((tmp/'inventory').rglob('*')):
            if p.is_file():
                assert fhash(p)==fhash(OUT/p.relative_to(tmp)),p
                totals['recomputed_inventory_files']+=1
    save(OUT/'reports/replay.json',dict(verified=totals,anonymous=audit))
    print('Replay',dict(totals))
if __name__=='__main__':replay()
