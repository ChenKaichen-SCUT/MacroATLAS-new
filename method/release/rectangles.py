"""Physical plans are immutable, with no signature or allocation API."""
from dataclasses import dataclass
from hashlib import sha256
import os
import json
from .frontend import BINARY
from .backends import MissingDecision

VERSION="release-active-v1"


def limits():
    return dict(PORT_BITS=int(os.getenv("MACROATLAS_PORT_BITS","1000000")),
                MATRIX_BYTES=int(os.getenv("MACROATLAS_MATRIX_BYTES","33554432")),
                GATE_LIMIT=int(os.getenv("MACROATLAS_GATE_LIMIT","2000000")))


@dataclass(frozen=True)
class Layout:
    step:int
    m:int
    b:int
    w:int
    estimatedPorts:int
    layoutHash:str

    @classmethod
    def create(cls,p,a,plan,i,m,b):
        n=p["n"]
        if not (0<=m<=a["effective"]-n and 0<=b<=a["effective"]-n):
            raise ValueError("outside original allocation")
        w=n+m
        ports=(1+int(bool(set(BINARY)&set(p["ops"]))))*m*(2*n+m-1)//2 if p["ops"] else 0
        fingerprint=[VERSION,plan["keyHash"],a["request"],i,m,b,w]
        key=sha256(json.dumps(fingerprint,separators=(",",":")).encode()).hexdigest()
        return cls(i,m,b,w,ports,key)

    def report(self):
        return dict(vars(self),matrixBytes=8*self.w**2)

    def check(self,resources):
        if self.estimatedPorts>resources["PORT_BITS"] or 8*self.w**2>resources["MATRIX_BYTES"]:
            raise MissingDecision("CAPACITY",self.report())


def start(f,o):
    guided=o["search"]=="guided"
    m=min(f["C"],max(1,f["mandatory"]+f["low"]) if guided else 1)
    if not f["operators"]: m=0
    if o["materialization"]=="full": m=f["C"]
    b=f["low"] if guided else 0 if o["search"]=="adaptive" else f["target"]
    return m,b


def advance(f,o,m,b,proof):
    grow=proof["X"]["reason"]=="OPEN"
    nxt=min(f["C"],m+(o["stride"] if grow else 0)),min(f["target"],b+o["stride"])
    if nxt==(m,b): raise ValueError("uncovered stationary domain")
    return nxt
