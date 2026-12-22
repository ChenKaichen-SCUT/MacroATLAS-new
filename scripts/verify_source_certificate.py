#!/usr/bin/env python3
"""Check a complete proof against the original external invocation."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from audit5.certificate import verify


def main():
    p=argparse.ArgumentParser(allow_abbrev=False,description=__doc__)
    p.add_argument("--request",type=Path,required=True)
    p.add_argument("--run",type=Path,required=True)
    p.add_argument("--timeout-ms",type=int,required=True)
    p.add_argument("--exhaustive",action="store_true",help="enumerate source graphs on tiny inputs only")
    args=p.parse_args()
    try:
        print(json.dumps(verify(args.request,args.run,timeout_ms=args.timeout_ms,exhaustive=args.exhaustive)))
    except Exception as exc:
        print("Rejected:",type(exc).__name__,str(exc),file=sys.stderr)
        return 1
    return 0


if __name__=="__main__":
    sys.exit(main())
