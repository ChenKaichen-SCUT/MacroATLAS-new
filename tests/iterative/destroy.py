"""C. Modify a copy of an honest external Macro run once per experiment."""
import json,sys,shutil
from pathlib import Path
from hashlib import sha256
from audit5.certificate import verify
from audit5.source import Invalid

req,base,options,d=map(Path,sys.argv[1:])
o=json.loads(options.read_bytes())
d.mkdir()
def save(p,z):p.write_text(json.dumps(z)+'\n')
def rows(p):return list(map(json.loads,p.read_bytes().splitlines()))
def journal(p,z):p.write_text(''.join(json.dumps(x)+'\n' for x in z))
def check(run,opts):
    return verify(req,run,True,config=opts,timeout_ms=120000)
def honest():
    v=check(base,o)
    assert v['proofLevel']=='source-enumerated' and v['verificationScope']=='external-invocation'
    assert v['status']=='OPTIMAL' and v['models']==v['calls']>=2
    return v['calls']
print('positive control',honest())
for key,reason in [('external','requested options'),('lock','exact lock, threshold or slice'),
                   ('meaning','complete decision correspondence'),('serial','journal'),
                   ('grade','source proof label'),('unfinished','incomplete outcome')]:
    copy=d/key
    shutil.copytree(base,copy)
    path=copy/'result.json'
    r=json.loads(path.read_bytes())
    p=copy/'events.jsonl'
    events=rows(p)
    q=next(copy.rglob('queries.jsonl'))
    qs=rows(q)
    opts=dict(o)
    if key=='external':opts['findAny']=not o['findAny']
    if key=='lock':
        item=next(z for z in qs if z['query']['kind']=='LEVEL' and z['query']['locks'])
        item['query']['locks'][0]+=1
        journal(q,qs)
    if key=='meaning':
        model=copy/qs[0]['model']
        octets=model.read_bytes()
        pos=octets.index(b'fact {\n')+7
        assert octets[pos:pos+2]==b'  '
        changed=octets[:pos]+b'!'+octets[pos+1:]
        assert len(changed)==len(octets) and sum(a!=b for a,b in zip(changed,octets))==1
        model.write_bytes(changed)
        events[0]['modelHash']=qs[0]['modelHash']=sha256(changed).hexdigest()
        journal(p,events);journal(q,qs)
        print('flip first required conjunct with updated digests',len(octets),len(changed),pos)
    if key=='serial':
        events[0]['call']=2
        journal(p,events)
    if key=='grade':save(path,dict(r,proofLevel='source-enumerated'))
    if key=='unfinished':save(path,dict(r,status='INCOMPLETE'))
    try:check(copy,opts)
    except Invalid as ex:assert str(ex)==reason,(key,ex)
    else:raise AssertionError(key)
    print(key,'rejected at',reason,'positive calls',honest())
