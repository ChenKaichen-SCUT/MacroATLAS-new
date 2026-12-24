"""Extract only a hash-pinned, unmodified archive to a new tree."""
import hashlib, pathlib, stat, sys, zipfile

src, dst = map(pathlib.Path, sys.argv[1:])
assert hashlib.file_digest(src.open('rb'), 'sha256').hexdigest() == '9cbc1c7559093103c01258d271944a9e38209107cf6105f38c781a3addaa7992'
dst.mkdir()
with zipfile.ZipFile(src) as z:
    (dst/'members.txt').write_text('\n'.join(z.namelist())+'\n')
    for m in z.infolist():
        p = dst / m.filename
        assert p.resolve().is_relative_to(dst.resolve()) and not stat.S_ISLNK(m.external_attr>>16)
        if not m.is_dir():
            p.parent.mkdir(parents=True,exist_ok=True)
            with p.open('xb') as f:
                f.write(z.read(m))
            p.chmod(0o444)
