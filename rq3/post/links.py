"""Resolve evidence pointers in a separate review copy, leaving the frozen export intact."""
from pathlib import Path
import json,sys,re,hashlib,shutil,collections
def repair(src,dst):
    dst.mkdir(exist_ok=False,parents=True)
    for p in src.iterdir():
        if p.name not in ('queries.jsonl','recomputation.json'):shutil.copyfile(p,dst/p.name)
    source=src/'queries.jsonl';target=dst/'queries.jsonl'
    with target.open('xb') as f:
        fixed=0;counts=collections.Counter()
        for b in source.read_bytes().splitlines(keepends=True):
            x=json.loads(b);prefix='raw/'+x['slot_id']+'/data.tar.zst!out/native/'
            folder=f"step-{x['step']}-{x['m']}"
            if x['logical_status'] is not None:
                assert x['evidence']==prefix+folder+'/queries.jsonl#'+str(x['logical'])
            else:
                old=x['evidence']
                assert old==prefix+folder+'/../../intent.jsonl#'+x['query_hash']
                new=prefix+'intent.jsonl#'+x['query_hash']
                b=b.replace(old.encode(),new.encode())
                assert json.loads(b)==dict(x,evidence=new)
                fixed+=1
            counts[str(x['logical_status'])]+=1
            f.write(b)
    out=dict(updated=fixed,rows=dict(counts),source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
             corrected_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),field='evidence',scoring_changed=False)
    print(json.dumps(out,sort_keys=True))
if __name__=='__main__':repair(Path(sys.argv[1]),Path(sys.argv[2]))
