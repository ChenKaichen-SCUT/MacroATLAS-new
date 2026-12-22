"""Physical capacity preflight and inclusive starting prefix."""
from .frontend import BINARY


def limits():
    return dict(PORT_BITS=1000000,MATRIX_BYTES=33554432,GATE_LIMIT=2000000)


def start(f):
    # A named binary can already be counted in low. This is a hint only.
    if not f["operators"]: return 0
    return min(f["C"],max(1,f["mandatory"]+f["low"]))


def layout(p,a,step,m):
    n=p["n"]
    w=n+m
    if m<0 or w>a["effective"]: raise ValueError("prefix out of range")
    roles=int(bool(p["ops"]))+int(any(o in BINARY for o in p["ops"]))
    ports=roles*m*(n+w-1)//2
    size=8*w*w
    if ports>limits()["PORT_BITS"] or size>limits()["MATRIX_BYTES"]:
        raise MemoryError("physical capacity exceeded")
    return dict(step=step,slots=m,w=w,estimatedPorts=ports,matrixBytes=size,semanticB=a["effective"])
