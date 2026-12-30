"""Create a public projection and a separate private supplement. Never stage the private tree."""
from pathlib import Path
import sys,shutil,json,hashlib,zipfile,datetime
from validate import sha,obj,write,require,records
public=Path('github/rq3')
review=Path('review')
out=Path('delivery')
def copy(src,dst):
    dst.parent.mkdir(exist_ok=True,parents=True)
    shutil.copyfile(src,dst)
def checksum(folder):
    files=sorted((p for p in folder.rglob('*') if p.is_file() and p!=folder/'SHA256SUMS'),key=lambda p:p.relative_to(folder).as_posix())
    hashes=''.join(sha(p)+'  '+p.relative_to(folder).as_posix()+'\n' for p in files)
    (folder/'SHA256SUMS').write_bytes(hashes.encode())
    return len(files)
def zip_folder(folder,zipname):
    with zipfile.ZipFile(zipname,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(folder.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(folder).as_posix())
    with zipfile.ZipFile(zipname) as z:
        require(z.testzip() is None,'zip')
        for line in z.read('SHA256SUMS').decode().splitlines():
            h,k=line.split('  ',1)
            require(hashlib.sha256(z.read(k)).hexdigest()==h,'zip data '+k)
    print(zipname,sha(zipname),zipname.stat().st_size)
if __name__=='__main__':
    acc=obj(Path('acceptance.json'))
    require(acc['result']=='COMPLETE_SCOPED','acceptance')
    require(Path('pointers.log').read_text().strip()=='VALIDATED_PENDING_ASK_REFERENCES 271','link check')
    corr=obj(Path('link-check.json'))
    rec=obj(Path('recomputed/recomputation.json'))
    require(rec['identical'] and rec['expected']==rec['observed'],'recalculation')
    rec.update(archive_sha256=acc['archive']['sha256'],pointer_repair=corr,checked_pending_references=corr['updated'],
       public_aggregate_hashes={k:sha(public/'review'/k) for k in ['summary.csv','contrasts.csv','mechanisms.csv','work.csv','pairs.csv','common_m.csv','exceptions.csv','conflicts.json']})
    write(Path('recomputation.json'),rec)
    shutil.copytree('post',public/'post',dirs_exist_ok=True)
    for k in ['recomputation.json','acceptance.json','REPRODUCING.md']:copy(k,public/k)
    for r in records(public/'review/runs.jsonl')+records(public/'review/steps.jsonl'):
        require(not set(r)&{'witness','diagnostic','pid','boot_id','session','token','sessionId','assignment','stdout','stderr','start_ns','end_ns','utc_ns','event'},'redaction')
    for p in public.rglob('*'):
        if p.is_file():
            require(p.suffix not in ('.zst','.log','.cnf','.tar','.ext4','.trace','.jar','.class','.zip') and p.name!='STARTED','private path')
            require(str(Path.cwd().resolve()).encode() not in p.read_bytes() and str(Path.home()).encode() not in p.read_bytes(),'host path')
    print('PUBLIC',checksum(public))
    zip_folder(public,out/'RQ3-light.zip')
    for name in ('link-check.json','REPORT.md','checks.json','cross.json','issues.json'):
        copy(public/'review'/name,review/name)
    private=out/'supplement'
    shutil.copytree('post',private/'post',dirs_exist_ok=True)
    shutil.copytree(review,private/'review',dirs_exist_ok=True)
    for k in ['acceptance.json','REPRODUCING.md','recomputation.json','pack.log','extract.log','recompute.log','pointers.log','audit0.log']:
        copy(k,private/k)
    write(private/'local-index.json',dict(archive=str((out/'RQ3-evidence.tar.zst').resolve()),digest=acc['archive']['sha256'],
          manifest='ledger/raw/R3-NNNN/index.json',evidence_root=str(Path('ledger/raw').resolve()),review=str(review.resolve()),
          withheld=['original traces and executable trees','boot ID, PID, tokens, private receipts','graphs, solver messages and decision CNF','machine images'],
          counts=obj(review/'checks.json')))
    print('PRIVATE SUPPLEMENT',checksum(private))
    zip_folder(private,out/'RQ3-supplement.zip')
    names=['RQ3-evidence.tar.zst','RQ3-supplement.zip','RQ3-light.zip']
    (out/'SHA256SUMS').write_bytes(''.join((acc['archive']['sha256'] if n.endswith('.zst') else sha(out/n))+'  '+n+'\n' for n in names).encode())
