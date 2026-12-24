"""Redacted derived diagnostics, bound to immutable native inputs."""
from native import *
import os,zipfile
from m_history import write
def collect():
    out=Path('review');out.mkdir(exist_ok=True)
    allrows=[];summary={}
    with zipfile.ZipFile(Path(os.environ['X'])/'rq4-work/original/rers-ltl.zip') as original:
        for p in Path('r').glob('*/*/*'):
            if p.is_file():
                assert p.read_bytes()==original.read('rers_19_industrial_ltl_training/'+p.relative_to("r").as_posix())
    for component in sorted(Path('systems').iterdir()):
        m=component.name
        alt={}
        for variant in sorted(component.iterdir()):
            v=variant.name
            k=Source(Path('r')/v/m)
            metadata=load(variant/'metadata.json')
            assert k.raw==metadata['hashes']
            save(out/'models'/m/v/'metadata.json',metadata)
            states=[]
            for lang in ['C','Java']:
                d=variant/lang
                dest=out/'models'/m/v/lang
                status=load(d/'status.json')
                save(dest/'status.json',status)
                if 'incomplete' in status:continue
                for name in ['histories.json','first.json']:
                    if (d/name).exists():shutil.copyfile(d/name,dest/name)
                stats=Counter()
                with gzip.open(d/'relation.jsonl.gz','rt') as src:
                    for index,line in enumerate(src):
                        q,state,path,options=json.loads(line)
                        for x,(e,y,j) in zip(k.inputs,options,strict=True):
                            assert k.out[q].get(x)==e
                            expect=k.steps[e][2] if e!=None else None
                            cat=category(expect,y)
                            live=bool(k.suffix.get(k.steps[e][3])) if e!=None else 'NA'
                            special='none' if expect=='none' else 'VoidReply' if expect and 'VoidReply' in expect else 'ordinary'
                            stats[cat,special,live]+=1
                            if cat in ('OK','BOTH_REJECT'):continue
                            allrows.append(dict(component=m,variant=v,language=lang,pair=index,state=q,edge=e,input=x,
                                expected=expect,actual=y,category=cat,special=special,continuable=live,
                                prefix=','.join(map(str,path)),errorEvent=2*len(path)+(cat!="EXTRA"),snapshot=state_id(state)))
                assert index+1==status['processed']
                # Missing matched edges with a matching reachable source may still be unsampled in an open frontier.
                counts=dict(by_observation=[[*key,count] for key,count in stats.items()],noneAccepted=sum(count for (c,s,l),count in stats.items() if c=='OK' and s=='none'),
                  noneRejected=sum(count for (c,s,l),count in stats.items() if c=='REJECT' and s=='none'),
                  otherRejected=sum(count for (c,s,l),count in stats.items() if c=='REJECT' and s!='none'),
                  extra=status['observations'].get('EXTRA',0),wrong=status['observations'].get('WRONG',0),
                  distinctHistories=len(status['split']),differentResponses=sum(x['outputs']>1 for x in status['split'].values()))
                save(dest/'counts.json',counts)
                if status['frontier']==0:
                    save(dest/'relation.json',[json.loads(l) for l in gzip.open(d/'relation.jsonl.gz','rt')])
                states.append(dict(lang=lang,**counts))
            alt[v]=states
        a=component/'arithmetic';second=a/'second.json'
        direct=[load(a/x/'status.json') for x in ['C','Java']]
        both=[{row[1]:row[2] for row in load(a/lang/'first.json') if row[0]=='log' and row[2]<row[-1]} for lang in ['C','Java']]
        outcome='X' if any(x['divergences'] or x['paths'].get('original') for x in direct) else 'P'
        if second.exists():
            assert all(not x['frontier'] and not x['divergences'] and not x['paths'].get('bad_log') for x in direct)
            assert outcome=='P'
            outcome='T'
            shutil.copyfile(second,out/'models'/m/'second.json')
        summary[m]=dict(primary=outcome,scope='arithmetic C and Java, subject to independent properties and log checks',by_variant=alt,
                        different_failure_rows=len(both[0].keys()^both[1].keys()),
                        different_first_positions=sum(both[0][i]!=both[1][i] for i in both[0].keys()&both[1].keys()))
    write(out/'divergences.csv',allrows)
    save(out/'models/decisions.json',summary)
    runs=[]
    for batch in ('diagnostic','adjusted'):
        for d in sorted(Path('vm',batch,'runs').glob('*-A*')):
            r=load(d/'receipt.json')
            files={str(p.relative_to(d)):sha(p.read_bytes()) for p in d.rglob('*') if p.is_file() and p.name!='receipt.json'}
            assert files==r['files']
            output=(d/'stdout').read_text()
            proc=(d/'out/exec').read_text()
            vm=re.findall(r' ThreadStackSize\s*=\s*(\d+)',output)
            real=[int(re.search(r'Thread attached[^\n]*\((\d+)K\)',a.read_text())[1]) for a in (d/'out').glob('attach*')]
            assert any('execve("/java/bin/java"' in l and '--_run' in l and '-Xmx4g' in l and '= 0' in l for l in proc.splitlines())
            runs.append(dict(id=d.name,batch=batch,receipt=sha((d/'receipt.json').read_bytes()),sha=r['sha256'],flagsKiB=vm,
                  attachmentKiB=real,exception='StackOverflowError' in output,deadline=r['deadline'],elapsedNs=r['elapsed_ns'],
                  queryFile='out/queries.tsv' in files,native=sum('execve(' in l and 'open-wbo' in l and '= 0' in l for l in proc.splitlines()),
                  cold=output.splitlines()[-1].split('"')[-2] if 'cold' in d.name else None))
    assert len(runs)==10
    assert len({r['cold'] for r in runs if r['cold']})==1
    assert all(r['native'] for r in runs if r['cold'])
    assert all(r['exception'] and not r['native'] for r in runs if not r['cold'] and r['batch']=='diagnostic')
    assert all(r['attachmentKiB']==[16384]*2 and r['deadline'] and not r['native'] for r in runs if not r['cold'] and r['batch']=='adjusted')
    save(out/'stack-controls.json',runs)
    save(out/'choices.json',dict(scored=False,ATLAS="launcher defaults",heap='4g',selector="OpenWBOWeighted",
      rationale="No evidence of completed resolution in either 32-row 16 MiB trial under the budget. Both time out before evidence of translation.",
      models={k:v['primary'] for k,v in summary.items()},additional=0))
    for name in ['front.json','a-stack.csv','m-timeout.csv','m-events.json','stack-extension.md','mechanism.json','model-budget.json']:
        shutil.copyfile(name,out/name)
if __name__=='__main__':collect()
