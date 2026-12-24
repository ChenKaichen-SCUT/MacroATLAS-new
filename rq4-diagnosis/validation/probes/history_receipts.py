"""Independent E1 evidence readback. Use only the original E1 driver and verifier."""
from delivery import OUT, RUN, rawcheck, fhash, load, certify, save, hashof
from pathlib import Path
import os, csv
public = Path(os.environ["OLD"]) / "rq4"
plan = load(public / "protocol/plan.json")
calls = load("batch/calls.json")["calls"]
assert fhash("batch/calls.json") == plan["calls_hash"]
with (public/"protocol/schedule.csv").open() as s:
    ordered = [(x["pack_id"], t) for x in csv.DictReader(s) for t in x["tool_order"]]
assert ordered == [(x["id"], x["tool"]) for x in calls]
assert {d.name for d in RUN.iterdir() if d.is_dir()} == {i+"-"+t for i,t in ordered}
audit = {}
for call in calls:
    pack, tool = call["id"], call["tool"]
    tag = pack + "-" + tool
    directory = RUN/tag
    raw = rawcheck(directory)
    assert all(raw[k] == v for k,v in call.items())
    delivered = load(public/"delivery"/(tag+".json"))
    digest = fhash(directory/"receipt.json")
    assert digest == delivered["receipt_sha256"]
    assert hashof(raw["files"]) == delivered["response_hash"]
    assert delivered["elapsed_ns"] == raw["elapsed_ns"] and delivered["exit_code"] == raw["exit_code"]
    inp = public/"public_inputs"/pack/("sketch.trace" if tool=="S" else "input.trace")
    assert delivered["input_sha256"] == fhash(inp) == call["sha256"]
    audit[tag] = dict(receipt=digest, raw_members=len(raw["files"]), delivery=delivered["delivery"])
    if tool == "M" and delivered["delivery"] == "VALID":
        proof = certify(inp, directory/"out/native")
        assert proof == delivered["certificate"] and proof["status"] == "OPTIMAL"
        audit[tag]["proof"] = proof
save("receipt-check.json", audit)
print("receipts", len(audit), "certificates", sum("proof" in d for d in audit.values()))
