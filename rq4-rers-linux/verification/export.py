"""Optional private-to-public audit export. No solver imports or writes to raw evidence."""
import argparse, csv, hashlib, json
from pathlib import Path

def load(p):
    return json.loads(p.read_bytes())

def sha(p):
    with p.open("rb") as h:
        return hashlib.file_digest(h, "sha256").hexdigest()

def encode(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"),allow_nan=False)

def subset(obj,fields):
    return {key:obj[key] for key in fields.split() if key in obj}

def export(folder):
    answers = folder / "blind"
    roots = list((folder / "raw").glob("batch-*/runs"))
    root, = roots
    for raw_line in (folder / "review/results.jsonl").read_bytes().splitlines():
        joined = json.loads(raw_line)
        slot = joined["slot"]
        d = root / slot
        receipt = load(d/"receipt.json")
        assert sha(d/"receipt.json") == joined["receipt_sha"]
        assert sha(d/"started.json") == receipt["files"]["started.json"]
        meta = answers / "candidates" / slot
        marker = answers / "evidence" / slot
        assert sha(marker) == joined["evidence_sha"]
        index, dec = load(marker), load(meta)
        assert index["delivery"] == sha(meta) and index["raw"] == joined["receipt_sha"]
        assert receipt["slot"] == index["slot"] == slot
        rec = subset(receipt,"slot tool input_sha trace exit_code start_ns end_ns elapsed_ns cleanup_ns kill_at deadline cpu_s peak_tree_rss_kib bundle plan denied")
        for leaf in ("stdout","stderr","kernel"):
            assert sha(d/leaf) == receipt["files"][leaf]
        log = "\n".join((d/z).read_text(encoding="utf-8",errors="replace") for z in ("stdout","stderr","kernel"))
        signatures = {
            "JAVA_STACK": "StackOverflowError",
            "JAVA_HEAP": "OutOfMemoryError",
            "JVM_FATAL": "A fatal error has been detected by the Java Runtime Environment",
            "G1_MARK_STACK": "Overflow during reference processing",
            "G1_MARK_SOURCE": "g1ConcurrentMark.cpp:",
        }
        record = dict(index=index,receipt=rec,started_sha=receipt["files"]["started.json"],
                      log_digests=subset(receipt["files"],"stdout stderr kernel"),
                      signatures=[k for k,v in signatures.items() if v in log],
                      assessment=subset(dec,"delivery phase certificate native_status flags actual_scope final_scope scopes backend failedStage initial_sat complete train_errors first_error root graph formula cost declared actualCalls visible port_changes new_nodes unreachable_old"))
        if index["blind"] is not None:
            name = index["blind"]
            assert sha(answers/"jobs"/name) == index["queries"]
            assert sha(answers/"answers"/name) == index["reply"]
            result = load(answers/"answers"/name)
            audit = subset(result,"order elapsed_ns limit_s")
            for side,q in result["directions"].items():
                e = subset(q,"status spot automaton product exit started_ns deadline_ns answer_ns elapsed_ns reason")
                e["query_sha256"] = hashlib.sha256(q["formula"].encode()).hexdigest()
                if q["status"] == "WITNESS":
                    e["witness_sha256"] = hashlib.sha256(encode(q).encode()).hexdigest()
                audit[side] = e
            record["audit"] = audit
        yield record

def main():
    p=argparse.ArgumentParser()
    p.add_argument("private",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    with args.output.open("xb") as f:
        for record in export(args.private):
            f.write(encode(record).encode()+b"\n")
if __name__=="__main__":
    main()

