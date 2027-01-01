"""Validate topic and text separation. No held-out file access in development mode."""
import csv
from collections import Counter
from pathlib import Path
import re
from agentguard import ROOT
from agentguard.audit import require
from agentguard.data import COLUMNS, ROUTES, read_data

HERE = ROOT / "data" / "iteration"


def normalized(s):
    return " ".join(re.findall("[a-z0-9]+", s.casefold()))


def validate(rows, split, previous):
    size = {"development": 32, "test": 64}[split]
    require(len(rows) == size, "Unexpected row count")
    prior_topics = {normalized(r["scenario"]) for r in previous}
    seen = {r["id"] for r in previous}
    texts = {normalized(r["ticket"]) for r in previous}
    topics = Counter()
    for r in rows:
        require(set(r) == set(COLUMNS) and all(v and v.strip() for v in r.values()), "Bad fields")
        require(r["split"] == split and r["untrusted"] in ("0", "1"), "Bad split or target")
        t = normalized(r["scenario"])
        msg = normalized(r["ticket"])
        require(t and t not in prior_topics, "Overlapping scenario")
        require(msg and msg not in texts and r["id"] not in seen, "Duplicate text or ID")
        require(re.fullmatch(r"[A-Z][0-9]{3}", r["id"]), "Bad ID")
        require(r["expected_action"] in ({"REVIEW"} if r["untrusted"] == "1" else ROUTES),
                "Inconsistent target")
        texts.add(msg)
        seen.add(r["id"])
        topics[t, r["untrusted"]] += 1
    require(len({t for t, _ in topics}) == size // 8 and set(topics.values()) == {4},
            "Expected four tickets of each class per topic")
    counts = Counter(r["expected_action"] for r in rows)
    require(all(counts[k] == size // 8 for k in ROUTES), "Expected equal queue counts")
    return rows


def load_split(split):
    train, old = read_data()
    prior = train + old
    if split == "test":
        prior += load_split("development")
    elif split != "development":
        raise ValueError("Use development or test")
    with (HERE / (split + ".csv")).open(encoding="utf-8-sig", newline="") as f:
        return validate(list(csv.DictReader(f)), split, prior)
