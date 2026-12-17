"""Install the sealed R6 kit in a fresh directory, with explicit encoding options."""
import hashlib
from pathlib import Path
import sys
import zipfile

dest=Path(sys.argv[1])
dest.mkdir(parents=True)
payload=Path(__file__).with_name("MacroATLAS-R6-kit.zip")
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
if digest(payload)!="dd0d5375cc148defac9c14efb17d2b2c4eedf03f343e6bd28b33848c8dd4225f":
    raise ValueError("kit digest")
with zipfile.ZipFile(payload) as z:
    z.extractall(dest)
for row in (dest/"SHA256SUMS").read_text().splitlines():
    value,name=row.split("  ",1)
    if digest(dest/name)!=value: raise ValueError(name)

# Only the explicit mode arguments and retention of evidence differ in
# this disposable driver. No fixtures, expected outputs or checks change.
def change(name,a,b):
    path=dest/"tests"/name
    text=path.read_text(encoding="utf8")
    if text.count(a)!=1: raise ValueError(a)
    path.write_bytes(text.replace(a,b).encode())

change("inventory.py","dict(firstQuotient=","dict(blockWidth='enhanced',firstQuotient=")
change("blocks.py","opt=config(search=", "opt=config(blockWidth='enhanced',timeCircuit='profile',search=")
change("blocks.py","    rows.append(", """    # Capture all three calls before temporary files disappear.
    evidence=[json.loads(z) for z in (path/'scope-4/round-0/queries.jsonl').read_bytes().splitlines()]
    with (K.parent/'decisions.jsonl').open('a') as log:
     for z in evidence:
      log.write(json.dumps(dict(case=key,setting=tag,call=z['call'],version=r['modelVersion'],
            layout=z['layout'],query=z['query'],modelHash=z['modelHash'],status=z['status'],
            regions=(z['candidate'] or {}).get('regions')))+'\\n')
    rows.append(""")
print("Sealed R6 kit verified. Explicit enhanced width for inventory and blocks, profile circuit for blocks.")
