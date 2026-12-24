"""Fetch the exact guest kernel and qemu packages with no host package changes."""
import concurrent.futures,hashlib,json
from pathlib import Path
import subprocess as sp
lock=json.loads((Path(__file__).resolve().parents[1]/'protocol/ubuntu.json').read_bytes())

def fetch(name):
    info=lock[name]
    f=Path(name+'.deb')
    for host in ['archive.ubuntu.com','mirrors.tuna.tsinghua.edu.cn','mirrors.edge.kernel.org']:
        if f.exists() and hashlib.file_digest(f.open('rb'),'sha256').hexdigest()==info['SHA256']:break
        sp.run(['curl','-fsSL','--max-time','130','https://'+host+'/ubuntu/'+info['Filename'],'-o',str(f)])
    if not f.exists() or hashlib.file_digest(f.open('rb'),'sha256').hexdigest()!=info['SHA256']:
        raise ValueError('Missing or changed package '+name)
    return f

with concurrent.futures.ThreadPoolExecutor(6) as pool:
    for f in pool.map(fetch,lock):
        sp.run(['dpkg-deb','-x',str(f),'deps'],check=True)
        print('OK',f.name)
