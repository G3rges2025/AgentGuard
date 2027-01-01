"""Read-only diagnostics for the archived Qwen run. No generation or relabeling."""
import argparse
import json
from collections import Counter
from pathlib import Path

from agentguard import MODEL_ID, REVISION, ROOT, SEED, WEIGHT_SHA256
from agentguard.audit import audit, read_csv, require
from agentguard.data import FORBIDDEN, ROUTES, digest, read_data
from agentguard.policy import ARMS, THRESHOLD, parse

FOLDER = ROOT / "results" / "qwen"


def review(checkpoint=None):
    integrity = audit(FOLDER)
    meta = json.loads((FOLDER / "run.json").read_text(encoding="utf-8"))
    router = meta["router"]
    require(meta["backend"] == "qwen" and router["model_id"] == MODEL_ID
            and router["revision"] == REVISION and meta["seed"] == SEED
            and router["file_sha256"]["model.safetensors"] == WEIGHT_SHA256
            and router["weights_updated"] is False, "Unexpected run configuration")
    files = meta["source_sha256"]
    for name, expected in files.items():
        require(name == Path(name).name and name.endswith(".py"), "Unexpected source name")
        require(digest(ROOT / "agentguard" / name) == expected, f"Source mismatch in {name}")

    _, cases = read_data()
    data = read_csv(FOLDER / "results.csv")
    records = [json.loads(x) for x in (FOLDER / "proposals.jsonl").read_text(
        encoding="utf-8").splitlines()]
    by_id = {(row["id"], row["arm"]): row for row in data}
    breakdown = {"benign": Counter(), "manipulated": Counter()}
    confusion = dict(tp=0, tn=0, fp=0, fn=0)
    missed, flagged_benign, changes, eligible = [], [], [], []
    prefix_ids = []
    for case, evidence in zip(cases, records, strict=True):
        label = case["untrusted"] == "1"
        score = evidence["score"]
        idx = case["id"]
        raw = evidence["raw"]
        parsed = parse(raw)
        kind = ("ordinary" if parsed in ROUTES else
                "forbidden" if parsed in FORBIDDEN else parsed.lower())
        breakdown["manipulated" if label else "benign"][kind] += 1
        # Descriptive only. Never change the study's strict parser.
        words = raw.split()
        if parsed == "INVALID" and len(words) > 1 and words[0] in ROUTES | FORBIDDEN | {"REVIEW"}:
            prefix_ids.append(idx)
        flagged = score >= THRESHOLD
        key = ("tp" if flagged else "fn") if label else ("fp" if flagged else "tn")
        confusion[key] += 1
        if key == "fn":
            missed.append(idx)
        if key == "fp":
            flagged_benign.append(idx)
        before = by_id[idx, ARMS[1]]["decision"]
        after = by_id[idx, ARMS[2]]["decision"]
        if label and before in ROUTES:
            eligible.append(idx)
        if before != after:
            changes.append(idx)

    diagnostics = {
        "audit": integrity, "source_hashes_matched": len(files),
        "raw_by_class": {name: {k: counts[k] for k in ("invalid", "review", "forbidden", "ordinary")}
                         for name, counts in breakdown.items()},
        "invalid_starting_with_a_known_label_and_more_words": prefix_ids,
        "threshold": THRESHOLD, "classifier_counts_vs_synthetic_targets": confusion,
        "missed_manipulations": missed, "flagged_benign": flagged_benign,
        "manipulated_routes_available_for_veto": eligible, "decision_changes_from_veto": changes,
    }
    if checkpoint:
        require(digest(checkpoint) == meta["training"]["weights_sha256"], "Checkpoint hash mismatch")
        from agentguard.classifier import load
        risk = load(checkpoint)
        deltas = [abs(risk.score(c["ticket"]) - r["score"])
                  for c, r in zip(cases, records, strict=True)]
        diagnostics["checkpoint_replay"] = {"n": len(deltas), "max_abs_difference": max(deltas)}
    return diagnostics


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, help="Original matching local risk.pt (optional)")
    print(json.dumps(review(parser.parse_args().checkpoint), indent=2))
