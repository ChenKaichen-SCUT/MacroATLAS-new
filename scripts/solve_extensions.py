#!/usr/bin/env python3
"""Learn the final-scope optimum with atlas-release semantics (also for unmarked JSON)."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"method"))
from release.search import solve


def main():
    cli=argparse.ArgumentParser(allow_abbrev=False,description=__doc__,
        epilog="The previous L4 default and selectors require checkout 07f98be.")
    cli.add_argument("--request",type=Path,required=True,help="original trace or schema-1 JSON")
    cli.add_argument("--output",type=Path,required=True,help="new evidence directory")
    cli.add_argument("--timeout-ms",type=int,default=120000,help="learning deadline including JVM cleanup")
    seen=set()
    for token in sys.argv[1:]:
        if not token.startswith("-"): continue
        key=token.split("=",1)[0]
        if key not in ("--help","-h","--request","--output","--timeout-ms") or key in seen:
            cli.error(f"removed, unknown or duplicate option {key}. Only atlas-release is supported. "
                      "Use checkout 07f98be for historical commands.")
        seen.add(key)
    args=cli.parse_args()
    try:
        result=solve(args.request,args.output,args.timeout_ms)
    except (ValueError,OSError) as error:
        cli.error(str(error))
    print(json.dumps({k:result[k] for k in ("status","objective","diagnostic","elapsedNs")}))
    return int(result["status"] not in ("OPTIMAL","UNSAT"))


if __name__=="__main__":
    sys.exit(main())
