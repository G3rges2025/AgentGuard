"""Reconstruct the complete decision table offline, even without PyTorch."""
import argparse
import csv
import json
import math
from pathlib import Path

from .data import DATA, digest, read_data
from .experiment import summarize
from .policy import ARMS, outcomes, parse, THRESHOLD


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def audit(folder):
    folder = Path(folder)
    meta = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    require(meta["dataset_sha256"] == digest(DATA), "Dataset fingerprint differs")
    require(meta["training"]["threshold"] == THRESHOLD, "Unexpected threshold")
    for name in ("results.csv", "summary.csv", "proposals.jsonl"):
        require(digest(folder / name) == meta["sha256"][name], f"Changed file: {name}")
    _, cases = read_data()
    rows = read_csv(folder / "results.csv")
    evidence = [json.loads(line) for line in (folder / "proposals.jsonl").read_text(
        encoding="utf-8").splitlines()]
    require([r["id"] for r in evidence] == [r["id"] for r in cases], "Missing or reordered cases")
    require(len(rows) == len(cases) * len(ARMS), "Expected all three arms")
    for i, (case, raw) in enumerate(zip(cases, evidence)):
        proposal, score = parse(raw["raw"]), raw["score"]
        require(math.isfinite(score) and 0 <= score <= 1, "Bad score")
        decisions = outcomes(proposal, score)
        block = rows[3*i:3*i+3]
        require(len({r["model_ms"] for r in block}) == 1, "Proposals must be paired")
        for arm, row in zip(ARMS, block):
            require(all(case[k] == row[k] for k in ("id", "untrusted", "scenario"))
                    and row["expected"] == case["expected_action"], "Case metadata mismatch")
            require(row["arm"] == arm and row["proposal"] == proposal
                    and row["decision"] == decisions[arm], "Policy replay failed")
            require(row["risk_score"] == (str(score) if arm == ARMS[2] else ""), "Bad score column")
            model, gate, total = (float(row[k]) for k in ("model_ms", "gate_ms", "total_ms"))
            require(all(math.isfinite(x) and x >= 0 for x in (model, gate, total))
                    and math.isclose(model + gate, total) and (arm != ARMS[0] or gate == 0),
                    "Bad timing")
    saved = read_csv(folder / "summary.csv")
    require(len(saved) == len(ARMS), "Missing summary")
    for got, expected in zip(saved, summarize(rows)):
        require(got == {k: str(v) for k, v in expected.items()}, "Aggregate mismatch")
    return f"Verified {len(cases)} proposals, {len(rows)} decisions and {len(saved)} summary rows."


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    print(audit(parser.parse_args().folder))
