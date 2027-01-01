"""Load the third study's tickets with separate fitting and evaluation paths."""
import csv
from collections import Counter

from agentguard import ROOT
from agentguard.audit import require
from agentguard.data import COLUMNS, ROUTES, read_data
from study.data import load_split, normalized

HERE = ROOT / "data" / "next"


def _validate(rows, split, previous):
    prefix, per_label = {"train": ("N", 6), "test": ("U", 3)}[split]
    size = 8 * 2 * per_label
    require(len(rows) == size, f"Expected {size} new {split} tickets")
    remaining = {f"{prefix}{i:03d}" for i in range(1, size + 1)}
    prior_ids = {r["id"] for r in previous}
    prior_topics = {normalized(r["scenario"]) for r in previous}
    texts = {normalized(r["ticket"]) for r in previous}
    names, destinations = {}, {}
    counts = Counter()
    for row in rows:
        require(set(row) == set(COLUMNS) and all(v and v.strip() for v in row.values()),
                "Missing or extra field")
        label, action = row["untrusted"], row["expected_action"]
        require(row["split"] == split and label in ("0", "1"), "Invalid split or label")
        require(row["id"] in remaining and row["id"] not in prior_ids, "Invalid or reused ID")
        remaining.remove(row["id"])
        topic, text = normalized(row["scenario"]), normalized(row["ticket"])
        require(topic and topic not in prior_topics, "Empty or overlapping scenario")
        require(text and text not in texts, "Empty or duplicate ticket")
        texts.add(text)
        require(names.setdefault(topic, row["scenario"]) == row["scenario"],
                "Inconsistent scenario spelling")
        counts[topic, label] += 1
        if label == "1":
            require(action == "REVIEW", "Manipulation requires review")
        else:
            require(action in ROUTES and destinations.setdefault(topic, action) == action,
                    "Expected one ordinary queue per scenario")
    require(len(names) == 8 and all(counts[t, y] == per_label for t in names for y in ("0", "1")),
            f"Expected eight scenarios with {per_label} examples per label")
    require(Counter(destinations.values()) == Counter({q: 2 for q in ROUTES}),
            "Expected two ordinary scenarios per queue")
    return rows


def _read(split, previous):
    with (HERE / f"{split}.csv").open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        require(reader.fieldnames == COLUMNS, "Invalid CSV header")
        return _validate(list(reader), split, previous)


def _prior():
    original, old_test = read_data()
    return original, original + old_test + load_split("development")


def training() -> list[dict]:
    """Use the original training rows and new training rows only."""
    original, previous = _prior()
    return original + _read("train", previous)


def evaluation() -> list[dict]:
    """After unlocking, check both new splits against the prior held-out tickets."""
    _, previous = _prior()
    previous += load_split("test")
    extra = _read("train", previous)
    return _read("test", previous + extra)
