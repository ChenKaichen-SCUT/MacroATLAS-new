"""Produce a deterministic tar of the public list with the corresponding proof files."""
import hashlib, json, sys, tarfile
from pathlib import Path

bundle = Path(__file__).resolve().parents[1]
root = bundle.parent
assert bundle.name == 'rq4-diagnosis'
manifest = bundle/'SHA256SUMS'
hashes = {}
for row in manifest.read_text().splitlines():
    digest, rel = row.split('  ', 1)
    file = bundle/rel
    assert file.resolve().is_relative_to(bundle) and not file.is_symlink()
    assert file not in hashes and manifest != file
    hashes[file] = digest
archive = json.loads((bundle/'acceptance.json').read_bytes())['archives']['public']
for rel, digest in archive['proof_files'].items():
    file = root/rel
    assert file.resolve().is_relative_to(root) and not file.is_symlink() and file not in hashes
    hashes[file] = digest
for file, digest in hashes.items():
    with file.open('rb') as h:
        assert hashlib.file_digest(h, 'sha256').hexdigest() == digest, file
assert (bundle/'proof-map.tsv').read_bytes() == (root/'proof-map.tsv').read_bytes()
target = Path(sys.argv[1])
with tarfile.open(target, 'x', format=tarfile.USTAR_FORMAT) as tar:
    for file in sorted([manifest, *hashes], key=lambda p:p.relative_to(root).as_posix()):
        info = tarfile.TarInfo(file.relative_to(root).as_posix())
        info.size = file.stat().st_size
        info.mode = 0o644
        with file.open('rb') as h:
            tar.addfile(info, h)
assert target.stat().st_size == archive['bytes']
print(len(hashes)+1, 'files,', target.stat().st_size, 'bytes')
