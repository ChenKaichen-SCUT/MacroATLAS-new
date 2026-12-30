"""Compare aggregate files obtained from the redacted records, byte for byte."""
from pathlib import Path
import hashlib,sys
def compare(a,b):
    for key in 'pairs.csv exceptions.csv common_m.csv summary.csv contrasts.csv mechanisms.csv work.csv conflicts.json'.split():
        h=hashlib.sha256((a/key).read_bytes()).hexdigest()
        if hashlib.sha256((b/key).read_bytes()).hexdigest()!=h:raise ValueError(key)
        print('OK',h,key)
if __name__=='__main__':compare(Path(sys.argv[1]),Path(sys.argv[2]))
