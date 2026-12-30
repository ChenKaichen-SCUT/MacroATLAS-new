"""Resolve every outstanding request against its actual recorded intent and FLUSH."""
import json,sys,tarfile,hashlib
from pathlib import Path
import zstandard as zstd
def verify(ledger,review):
    n=0;seen=set()
    for b in (review/'queries.jsonl').read_bytes().splitlines():
        q=json.loads(b)
        if q['logical_status'] is not None:continue
        name,loc=q['evidence'].split('!')
        member,key=loc.split('#')
        if q['slot_id'] in seen or name!='raw/'+q['slot_id']+'/data.tar.zst' or member!='out/native/intent.jsonl':raise ValueError(loc)
        seen.add(q['slot_id'])
        found=False
        with (ledger/name).open('rb') as src,zstd.ZstdDecompressor().stream_reader(src) as raw,tarfile.open(fileobj=raw,mode='r|') as a:
            for t in a:
                if t.name.removeprefix('./')!=member:continue
                intent=list(map(json.loads,a.extractfile(t).read().splitlines()))
                plans=[z for z in intent if z['event']=='PLAN' and z['hash']==key and z['session']==q['session'] and z['seq']==q['plan_seq']]
                if len(plans)!=1 or plans[0]['query']['kind']!=q['kind'] or intent[-1]['event']!='FLUSH' or intent[-1]['seq']!=q['ask_seq'] or intent[-1]['op']!='ASK':
                    raise ValueError(q['slot_id'])
                found=True
                break
        if not found:raise ValueError(q['slot_id'])
        n+=1
    print('VALIDATED_PENDING_ASK_REFERENCES',n)
if __name__=='__main__':verify(Path(sys.argv[1]),Path(sys.argv[2]))
