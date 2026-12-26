"""Recreate the byte-identical public zip from the checked-in file manifest."""
import argparse, hashlib, io, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def digest(b):
    return hashlib.sha256(b).hexdigest()
def package():
    manifest=(ROOT/'verification/files.sha256').read_bytes()
    entries=[x.split('  ',1) for x in manifest.decode().splitlines()]
    assert len(entries)==len(set(name for _,name in entries))
    result=io.BytesIO()
    with zipfile.ZipFile(result,'w',compression=zipfile.ZIP_STORED) as z:
        for h,name in entries+[(digest(manifest),'verification/files.sha256')]:
            p=ROOT/name
            assert p.resolve().is_relative_to(ROOT) and not p.is_symlink()
            assert p.relative_to(ROOT).as_posix()==name
            data=p.read_bytes()
            assert digest(data)==h,name
            rec=zipfile.ZipInfo('rq4-rers-linux/'+name)
            rec.create_system=3
            rec.external_attr=0o100644<<16
            z.writestr(rec,data)
    return result.getvalue()
if __name__=='__main__':
    assert __debug__
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    data=package()
    name='RQ4-RERS-Linux-public.zip'
    result=digest(data)+'  '+name
    assert result in (ROOT/'package.sha256').read_text().splitlines()
    if args.output:
        with (args.output/name).open('xb') as f:f.write(data)
    print(result)

