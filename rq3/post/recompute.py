"""Read a private extraction, never dispatch. Use an empty directory outside the archive."""
import sys,subprocess as sp,hashlib,json,datetime
from pathlib import Path
home=Path(__file__).resolve().parent.parent
def hash_file(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def check_files(base):
    count=0
    for line in (base/'SHA256SUMS').read_text(encoding='utf8').splitlines():
        h,s=line.split('  ',1)
        p=(base/s).resolve()
        if not p.is_relative_to(base.resolve()) or hash_file(p)!=h:raise ValueError('archive member '+s)
        count+=1
    return count
def main(out,n):
    if out.exists() or out.resolve().is_relative_to(home):raise ValueError('choose a new path outside the extracted evidence')
    begin=datetime.datetime.now(datetime.timezone.utc).isoformat()
    verified=check_files(home)
    print('ARCHIVE_SHA256_OK',verified,flush=True)
    def run(file,*args):
        sp.run([sys.executable,'-B','-u',str(home/file),*map(str,args)],check=True)
    run('post/offline.py',home/'ledger',out,n)
    run('post/tables.py',out,out)
    run('post/validate.py',home,out,out/'checks.json')
    expected={p.name:hash_file(p) for p in sorted((home/'review').iterdir()) if p.is_file()}
    current={p.name:hash_file(p) for p in sorted(out.iterdir()) if p.is_file()}
    result=dict(start_utc=begin,finish_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),archive_members=verified,
        expected=expected,observed=current,identical=expected==current,mode='offline',workers=n)
    (out/'recomputation.json').write_bytes((json.dumps(result,sort_keys=True,indent=1)+'\n').encode())
    if expected!=current:raise ValueError('outputs do not match')
    print('BYTE_IDENTICAL',len(current),flush=True)
if __name__=='__main__':main(Path(sys.argv[1]).resolve(),int(sys.argv[2]) if len(sys.argv)>2 else 4)
