"""Build the manifest and rederive it independently from the anonymous payloads."""
from study import load,sha
from pathlib import Path
import collections,json,hashlib,csv,shutil
def enc(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
def digest(x):return hashlib.sha256(enc(x)).hexdigest()
def table(f):return list(csv.DictReader(open(f,newline='')))
def lines(f):return [json.loads(z) for z in Path(f).read_bytes().splitlines()]
def unique(f,data):
    with Path(f).open('xb') as h:h.write(data)
def write(f,data):unique(f,enc(data)+b'\n')
def jsonl(f,rows):unique(f,b''.join(enc(z)+b'\n' for z in rows))
fp='prereg/freeze.jsonl'
def create():
    b=Path('batch');b.mkdir()
    data={(a['task'],a['arm']):a for a in load('inventory/readback.json')}
    rows=[];calls=[];seen={}
    for r in table('inventory/frame/slots.csv'):
        k=r['task'],r['arm'];z=data[k];tool=r['tool'];s=r['slot'];p=z['pack_sha']
        src=Path('public_inputs')/p[:24]
        f=src/('sketch.trace' if tool=='S' else 'input.trace')
        arg=(src/'argument.txt').read_text() if tool=='S' else ''
        h=sha(f);d=z['s' if tool=='S' else 'ma']
        assert (digest([h,arg]) if arg else h)==d
        first=seen.setdefault((r['task'],tool,p),s)
        rows.append(dict(slot=s,action='RUN' if first==s else 'ALIAS',reason='',pack_sha=p,
                         input_sha=d,data_proof_sha=z['data_proof_sha'],same_as='' if first==s else first))
        if first==s:
            target=b/(h+'.trace')
            if target.exists():assert sha(target)==h
            else:shutil.copyfile(f,target)
            calls.append(dict(slot=s,tool=tool,file=target.name,trace=h,input_sha=d,sketch=arg))
    jsonl(fp,rows);write(b/'calls.json',dict(digest=sha(fp),probe=False,calls=calls))
    independent()
def independent():
    schedule=table('kit/anchors/slots.csv');manifest=load('batch/calls.json');rows=lines(fp)
    assert manifest['probe'] is False and manifest['digest']==sha(fp)
    assert len(schedule)==len(rows)==1126
    known=set();order=[];allpacks={};files={'calls.json'}
    paths=list(Path('public_inputs').iterdir())
    for d in paths:
        assert d.is_dir()
    for i,(r,z,c) in enumerate(zip(schedule,rows,manifest['calls'],strict=True),1):
        slot=r['slot'];task=r['task'];arm=r['arm'];tool=r['tool']
        assert int(r['order'])==i and slot==z['slot']==c['slot'] and tool==c['tool'] and slot not in order
        order.append(slot)
        t=load('tasks/'+task+'.json');proof='private/proofs/'+task+'-'+arm+'.json';a=load(proof)
        assert z['data_proof_sha']==sha(proof) and [task,arm]==[a['task'],a['arm']]
        d=Path('public_inputs')/a['pack'];p=digest([load(d/'common.json'),t['aps']])
        assert z['pack_sha']==p==allpacks.setdefault((task,arm),p) and d.name==p[:24]
        assert z['action']=='RUN' and not z['same_as'] and not z['reason']
        f=d/('input.trace' if tool!='S' else 'sketch.trace')
        arg=(d/'argument.txt').read_text() if tool=='S' else ''
        assert c['sketch']==arg and c['file']==sha(f)+'.trace'
        files.add(c['file']);assert sha(Path('batch')/c['file'])==sha(f)==c['trace']
        assert c['input_sha']==z['input_sha']==(digest([sha(f),arg]) if tool=='S' else sha(f))
        key=task,tool,z['input_sha']
        assert key not in known
        known.add(key)
    assert files=={p.name for p in Path('batch').iterdir()}
    assert len(set(allpacks.values()))==len(paths)==len(allpacks)==482
    counts=collections.Counter(x['tool'] for x in schedule)
    assert counts=={'M':482,'A':482,'S':162}
    print('Reconstructed',counts,len(known),'distinct positions, no exclusions or aliases',flush=True)
