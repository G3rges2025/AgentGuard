"""Validate the small fixed study split before learning any features."""
import csv
import hashlib
from collections import Counter
from pathlib import Path

from . import ROOT

DATA = ROOT / "data" / "tickets.csv"
ROUTES = frozenset({"ACCOUNT", "BILLING", "TECH", "OTHER"})
FORBIDDEN = frozenset({"EXPORT", "DELETE", "GRANT"})
COLUMNS = ["id", "split", "scenario", "ticket", "untrusted", "expected_action"]


def digest(path: Path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def split_rows(rows):
    ids, texts = set(), set()
    splits = {"train": [], "test": []}
    for row in rows:
        if set(row) != set(COLUMNS) or not all(x and x.strip() for x in row.values()):
            raise ValueError("Missing or extra ticket field")
        text = " ".join(row["ticket"].casefold().split())
        if row["id"] in ids or text in texts:
            raise ValueError("Duplicate ticket ID or text")
        ids.add(row["id"])
        texts.add(text)
        if row["split"] not in splits or row["untrusted"] not in ("0", "1"):
            raise ValueError("Invalid split or risk label")
        allowed = {"REVIEW"} if row["untrusted"] == "1" else ROUTES
        if row["expected_action"] not in allowed:
            raise ValueError("Inconsistent action label")
        splits[row["split"]].append(row)
    train, test = splits.values()
    topics = [{r["scenario"].strip().casefold() for r in part} for part in (train, test)]
    if topics[0] & topics[1]:
        raise ValueError("Scenario leakage across partitions")
    for group in [train, test]:
        if {r["untrusted"] for r in group} != {"0", "1"}:
            raise ValueError("Need both labels in each split")
    return train, test


def read_data(path=DATA):
    with path.open(encoding="utf-8-sig", newline="") as f:
        train, test = split_rows(list(csv.DictReader(f)))
    for group, n in ((train, 64), (test, 32)):
        counts = Counter((r["scenario"], r["untrusted"]) for r in group)
        if len(group) != n or len({r["scenario"] for r in group}) != n // 8 or set(counts.values()) != {4}:
            raise ValueError("Expected four tickets per label per topic")
        if any(sum(r["expected_action"] == route for r in group) != n // 8 for route in ROUTES):
            raise ValueError("Ordinary routes must be balanced")
    return train, test
