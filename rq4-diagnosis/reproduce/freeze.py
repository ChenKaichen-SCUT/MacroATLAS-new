from sampling import *
from pathlib import Path
out=Path('out')
priv=out/'private'
public=out/'public_inputs'
prot=out/'protocol'

from recheck_programs import DR,REVIEW,grades,grade
def driver_files():
    return {p.name:fhash(p) for p in sorted((DR/'reproduce').iterdir()) if p.is_file()}

def imports():
    old=Path(os.environ['ORIGINAL'])/'out'
    cfg=load(DR/'protocol/protocol.json')
    lock=cfg['cohort']
    assert fhash(old/'protocol/plan.json')==lock['plan']
    assert fhash(old/'protocol/samples.csv')==lock['samples']
    original=load(old/'protocol/plan.json')
    for key in ['tasks','schedule']:
        assert fhash(old/'protocol'/(key+'.csv'))==original[key+'_hash']
    for name in ['private','public_inputs']:shutil.copytree(old/name,out/name)
    assert original['private_hashes']=={str(f.relative_to(out)):fhash(f) for f in priv.rglob('*') if f.is_file()}
    def read(key):return list(csv.DictReader((old/'protocol'/(key+'.csv')).open()))
    tasks=read('tasks');samples=read('samples');schedule=read('schedule')
    assert set(original['inputs'])=={s['pack_id'] for s in schedule}
    for s in schedule:
        uid=s['pack_id'];root=public/uid
        f=root/'input.trace';sk=root/'sketch.trace'
        idx=load(root/'index.json')
        assert idx==original['inputs'][uid] and fhash(f)==idx['ma']
        assert (fhash(sk) if sk.exists() else None)==idx['s']
        b=load(root/'bundle.json')
        assert hashof(b)==s['train_bundle_sha256']==idx['train_bundle_sha256']
        traces,observed=readback(f,sk if sk.exists() else None,idx['sketch'])
        assert observed==idx['parser'] and traces==b['traces']
    assert fhash(old.parent/'batch/calls.json')==original['calls_hash']
    return schedule,tasks,samples,load(old.parent/'batch/calls.json')['calls']

def freeze():
    assert len(load(prot/'preflight.json')['cases'])==10
    g=grades()
    original,tasks,samples,expected=imports()
    previous={x['component_id'] for x in original}
    assert all(g[q]=='T' for q in previous)
    additions={q for q,v in g.items() if v=='T'}-previous
    tasks=[x for x in tasks if x['component_id'] not in additions]
    assert all(x['grade']==g[x['component_id']] for x in tasks)
    agenda=[];tools=c.Counter()
    for m in sorted(additions):
        k=Model(m)
        for r in load('audit/'+m+'/properties.json'):
            i=r['id'];level=g[m]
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
    agenda=original+agenda
    for index,x in enumerate(agenda,1):
        order=['MAS','ASM','SMA','MSA','SAM','AMS'] if x['pool']=='completion_three' else ['MA','AM']
        if index>len(original):
            x['sequence']=index
            x['tool_order']=order[tools[x['pool']]%len(order)]
        tools[x['pool']]+=1
        uid=x['pack_id'];idx=load(out/x['public_inputs_index'])
        for a in x['tool_order']:
            src=public/uid/('input.trace' if a!='S' else 'sketch.trace')
            file=fhash(src)[:20]+'.trace'
            shutil.copyfile(src,batch/file)
            calls.append(dict(id=uid,tool=a,file=file,sha256=fhash(src),sketch=idx['sketch'] if a=='S' else None))
    assert calls[:len(expected)]==expected
    assert len(calls)==sum(len(x['tool_order']) for x in agenda)
    table(prot/'schedule.csv',header('schedule'),agenda)
    table(prot/'tasks.csv',header('tasks'),tasks)
    table(prot/'samples.csv',list(samples[0]),samples)
    save(batch/'calls.json',dict(probe=False,calls=calls))
    assert len(calls)==len({(x['id'],x['tool']) for x in calls})
    save(prot/'plan.json',dict(protocol='rq4-diagnosis-1',seed=[17,41,83],grades=g,
            candidate=load(DR/'protocol/protocol.json')['pinned']['M']['rev'],config=fhash(DR/'protocol/protocol.json'),
            imported=[x['pack_id'] for x in original],extra=len(agenda)-len(original),evidence=fhash(DR/'G2.sha256'),
            export=fhash('out/protocol/export.json'),samples_hash=fhash(prot/'samples.csv'),
            distribution=tools,calls=len(calls),calls_hash=fhash(batch/'calls.json'),
            schedule_hash=fhash(prot/'schedule.csv'),tasks_hash=fhash(prot/'tasks.csv'),
            preflight_hash=fhash(prot/'preflight.json'),inputs={x['pack_id']:load(out/x['public_inputs_index']) for x in agenda},
            artifacts=load('out/protocol/export.json')['installed'],
            generator=driver_files(),
            private_hashes={str(f.relative_to(out)):fhash(f) for f in sorted(priv.rglob('*')) if f.is_file()}))
    print('Frozen',tools,len(calls),fhash(prot/'plan.json'))

if __name__=='__main__':freeze()
