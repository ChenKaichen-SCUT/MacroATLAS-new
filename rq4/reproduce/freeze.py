from sampling import *
from pathlib import Path
out=Path('out')
priv=out/'private'
public=out/'public_inputs'
prot=out/'protocol'

def grade(m):
    cov=load('audit/'+m+'/coverage.json')
    if cov['mismatch'] or cov['bad_original_logs']:return 'X'
    if cov['remaining_frontier'] or cov['bad_access'] or cov['bad_extended_logs']:return 'P'
    assert cov['listed']==cov['seen_edges'] and all(x['match'] for x in load('audit/'+m+'/properties.json'))
    return 'T'

def freeze():
    assert len(load(prot/'preflight.json')['cases'])==10
    ords=[];tasks=[];samples=[];agenda=[];tools=c.Counter()
    for m in ['m217','m34','m85']:
        k=Model(m)
        for r in load('audit/'+m+'/properties.json'):
            i=r['id'];level=grade(m)
            kinds=['completion','repair']
            if level=='T':plans={kind:choose(k,r,kind) for kind in kinds}
            else:plans={kind:dict(reason='MODEL_'+level) for kind in kinds}
            candidates=None
            if any('reason' not in p for p in plans.values()):
                candidates=pool(k,r,plans)
                save(priv/m/str(i)/'pool.json',candidates)
            for kind,p in plans.items():
                entry=dict(component_id=m,property_id=i,task_kind=kind,operators=SYMS,q=15,grade=level,
                           train_eligible=False,exclusion_reason=p.get('reason',''))
                tasks.append(entry)
                if 'reason' in p:continue
                seed_key=lambda a,b:rank(m,i,kind,a,b)
                ap=p['aps'];n=len(ap)
                group='repair_pair' if kind=='repair' else 'completion_three' if n<=26 else 'completion_pair_extra'
                rel=Path('private')/m/str(i)/kind
                d=out/rel
                save(d/'plan.json',p); save(d/'aps.json',ap)
                entry.update(defect_or_hole=p['type'],public_mask_or_trusted_hash=hashof(p['visible']),
                             private_fault_path=str(rel/'plan.json') if kind=='repair' else '',
                             private_reference_witness=str(rel/'plan.json'),ap_order_path=str(rel/'aps.json'),
                             common_tools='MAS' if group=='completion_three' else 'MA')
                w,packs,stats=words(k,r,p,candidates,seed_key)
                save(d/'words.json',w);save(d/'stats.json',stats)
                print(m,i,kind,dict(stats),[x['h'] for x in packs],flush=True)
                if not packs:
                    entry.update(exclusion_reason='INSUFFICIENT_DISTINCT_WORDS');continue
                entry['train_eligible']=True
                for pack in packs:
                    start=time.monotonic_ns()
                    seed=pack['seed']
                    uid=seed_key('pack',seed)[0][:16]
                    b=dict(aps=['x'+str(j) for j in range(n)],traces=pack['traces'],operators=SYMS.split(','),q=15,
                           task_kind=kind,structure=p['visible'],constraint=p['code'])
                    root=public/uid
                    save(root/'bundle.json',b)
                    f=root/'input.trace';s=sk=None
                    txt=text_for(pack['traces'])
                    f.write_text(txt+SYMS+'\n---\n[15]\n---\n---\n'+p['code'])
                    if group=='completion_three':
                        s=root/'sketch.trace'
                        s.write_text(txt+'---\n'+','.join(string.ascii_lowercase[:n]))
                        sk=prefix(replace(p['visible']['mask'],dict(zip(b['aps'],string.ascii_lowercase))))
                    convert=time.monotonic_ns()-start
                    actual,hashes=readback(f,s,sk)
                    assert actual==pack['traces'] and hashes[0]=='15'
                    save(root/'index.json',dict(ma=fhash(f),s=fhash(s) if s else None,sketch=sk,parser=hashes,train_bundle_sha256=hashof(b)))
                    save(d/(str(seed)+'.json'),dict(uid=uid,ids=pack['ids'],h=pack['h']))
                    agenda.append(dict(pack_id=uid,component_id=m,property_id=i,task_kind=kind,pool=group,seed=seed,
                                       grade=level,train_bundle_sha256=hashof(b),public_inputs_index=str((root/'index.json').relative_to(out))))
                    samples.append(dict(pack_id=uid,component_id=m,property_id=i,task_kind=kind,seed=seed,
                                        H=pack['h'],conversion_ns=convert,**{z:sum(a['source']==z and a['key'] in pack['ids'] for a in w) for z in ('log','model','product')},
                                        **{'hidden_'+str(int(flag)):sum(a['partition']=='holdout' and a['positive']==flag for a in w) for flag in (True,False)}))
    agenda.sort(key=lambda x:(x['seed'],x['component_id'],x['task_kind'],rank(x['component_id'],x['property_id'],x['task_kind'],'order',x['seed'])))
    calls=[];batch=Path('batch');batch.mkdir()
    for index,x in enumerate(agenda,1):
        order=['MAS','ASM','SMA','MSA','SAM','AMS'] if x['pool']=='completion_three' else ['MA','AM']
        x['sequence']=index;x['tool_order']=order[tools[x['pool']]%len(order)];tools[x['pool']]+=1
        uid=x['pack_id'];idx=load(out/x['public_inputs_index'])
        for a in x['tool_order']:
            src=public/uid/('input.trace' if a!='S' else 'sketch.trace')
            file=fhash(src)[:20]+'.trace'
            shutil.copyfile(src,batch/file)
            calls.append(dict(id=uid,tool=a,file=file,sha256=fhash(src),sketch=idx['sketch'] if a=='S' else None))
    table(prot/'schedule.csv',header('schedule'),agenda)
    table(prot/'tasks.csv',header('tasks'),tasks)
    table(prot/'samples.csv',list(samples[0]),samples)
    save(batch/'calls.json',dict(probe=False,calls=calls))
    assert len(calls)==len({(x['id'],x['tool']) for x in calls})
    save(prot/'plan.json',dict(protocol='rq4-v1',seed=[17,41,83],grades={m:grade(m) for m in ['m217','m34','m85']},
            distribution=tools,calls=len(calls),calls_hash=fhash(batch/'calls.json'),
            schedule_hash=fhash(prot/'schedule.csv'),tasks_hash=fhash(prot/'tasks.csv'),
            preflight_hash=fhash(prot/'preflight.json'),inputs={x['pack_id']:load(out/x['public_inputs_index']) for x in agenda},
            artifacts={f:fhash(f) for f in ['AO/bin/Atlas.jar','AO/lib/open-wbo','M/lib/AlloyMax-1.0.3.jar','SO/algorithm_tree_new.py','observer-A.diff','observer-S.diff']},
            generator={f.name:fhash(f) for f in Path(__file__).parent.glob('*.py') if f.name in ['models.py','logic.py','freeze.py','tasks.py','sampling.py','shared.py','dispatch.py']},
            private_hashes={str(f.relative_to(out)):fhash(f) for f in sorted(priv.rglob('*')) if f.is_file()}))
    print('Frozen',tools,len(calls),fhash(prot/'plan.json'))

if __name__=='__main__':freeze()
