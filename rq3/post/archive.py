"""Create or extract the fixed local-only evidence bundle with byte-level checks."""
import sys,tarfile,hashlib,io,json,os,shutil
from pathlib import Path
import zstandard as zs
def hash_file(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def pack(dst):
    files=[]
    for d in ['exp','ledger','stage','up','review0','post','kit']:
        for p in Path(d).rglob('*'):
            if p.is_file():
                if '__pycache__' in p.parts:raise ValueError('bytecode cache')
                files.append((p,p.as_posix().replace('review0/','review/')))
    for k in ['env/base.ext4','env/guest.ext4','env/vmlinuz-7.0.0-56-generic','env/fetch.py','env/usr.tar',
              'acquire.py','g0.log','draft.log','formal.log','formal.exit','audit0.log','REPRODUCING.md']:
        files.append((Path(k),k))
    if len({n for p,n in files})!=len(files):raise ValueError('duplicate entry')
    records=[]
    dst.parent.mkdir(exist_ok=True)
    with dst.open('xb') as out,zs.ZstdCompressor(level=2,threads=3).stream_writer(out,closefd=False) as writer,tarfile.open(fileobj=writer,mode='w|',bufsize=2**20) as tar:
        for i,(p,k) in enumerate(sorted(files,key=lambda x:x[1]),1):
            info=tar.gettarinfo(str(p),arcname=k);info.uid=info.gid=0;info.uname=info.gname=''
            if not info.isfile():raise ValueError('non-file '+k)
            info.mode=0o644
            with p.open('rb') as f:tar.addfile(info,f)
            records.append(hash_file(p)+'  '+k+'\n')
            if i%2000==0:print('PACK',i,flush=True)
        content=''.join(records).encode()
        m=tarfile.TarInfo('SHA256SUMS');m.size=len(content)
        tar.addfile(m,io.BytesIO(content))
    digest=hash_file(dst)
    dst.with_name(dst.name+'.sha256').write_bytes((digest+'  '+dst.name+'\n').encode())
    print('PACKED',len(records),dst.stat().st_size,digest,flush=True)
def extract(path,dst):
    expected=path.with_name(path.name+'.sha256').read_text().split()[0]
    if hash_file(path)!=expected:raise ValueError('archive checksum')
    dst.mkdir(parents=True,exist_ok=False);count=0
    with path.open('rb') as f,zs.ZstdDecompressor().stream_reader(f) as reader,tarfile.open(fileobj=reader,mode='r|',bufsize=2**20) as tar:
        for m in tar:
            p=dst/m.name
            if not m.isfile() or '..' in Path(m.name).parts or not p.resolve().is_relative_to(dst.resolve()):raise ValueError(m.name)
            p.parent.mkdir(parents=True,exist_ok=True)
            with p.open('xb') as out:shutil.copyfileobj(tar.extractfile(m),out,2**20)
            count+=1
            if count%2000==0:print('EXTRACT',count,flush=True)
    print('EXTRACTED',count,flush=True)
if __name__=='__main__':
    if sys.argv[1]=='pack':pack(Path(sys.argv[2]))
    elif sys.argv[1]=='extract':extract(Path(sys.argv[2]),Path(sys.argv[3]))
    else:raise ValueError('pack or extract')
