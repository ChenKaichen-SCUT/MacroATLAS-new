"""Explicit real object choices for the matched ATLAS-B decision path."""
from release.frontend import BINARY


def explicit(c,p,a,v):
    previous=1
    for i in range(p["n"],a["effective"]):
        for op in p["ops"]:
            v[op][i,]=c.variable(f"tag/{i}/{op}")
        on=c.any(v[op][i,] for op in p["ops"])
        binary=c.any(v[o][i,] for o in p["ops"] if o in BINARY)
        c.unique(f"tag/{i}",[v[o][i,] for o in p["ops"]],None)
        v["DAGNode"][i,]=on
        c.add(f"prefix/{i}",c.any((previous,-on)))
        for role,exists in (("l",on),("r",binary)):
            choices=[c.variable(f"{role}/{i}/{j}") for j in range(i)]
            c.unique(f"{role}/{i}",choices,exists)
            v[role].update({(i,j):bit for j,bit in enumerate(choices)})
        previous=on
