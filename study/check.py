"""Rebuild decisions and measurements using saved raw proposals and scores. No torch needed."""
from pathlib import Path
import argparse
from itertools import groupby
import json
import math

from agentguard.audit import audit, read_csv, require
from agentguard.data import ROUTES, FORBIDDEN, digest
from agentguard.policy import ARMS, parse, outcomes, THRESHOLD
from agentguard import ROOT
from decoding_check import paired
from .data import HERE, load_split
from .run import LOCK, validate_lock, BASE, aggregate, cases_to_rows, REFERENCE, guided_prompt


def check(folder):
    info = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    split = info["split"]
    if split == "test":
        validate_lock()
        require(info["lock_sha256"] == digest(LOCK), "Wrong lock")
    require(info["input_sha256"] == digest(HERE / (split+".csv")), "Wrong input")
    baseline = json.loads(BASE.read_text(encoding="utf8"))
    require(info["training"] == baseline["training"], "Wrong risk checkpoint")
    require(info["router"] == {k:v for k,v in baseline["router"].items() if k!="prompt"},
            "Decoder changed")
    for name in ("results.csv", "summary.csv", "proposals.jsonl"):
        require(info["hashes"][name] == digest(folder / name), "Changed file: " + name)
    names = list(info["prompts"])
    require(names == ["reference","guided"], "Missing prompt")
    require(info["prompts"] == {"reference": REFERENCE, "guided": guided_prompt()}, "Prompt mismatch")
    cases = load_split(split)
    evidence = [json.loads(x) for x in (folder / "proposals.jsonl").read_text(encoding="utf8").splitlines()]
    require(len(evidence)==2*len(cases) and info["cases"]==len(cases), "Missing proposals")
    rows = []
    for i, case in enumerate(cases):
        pair = evidence[2*i:2*i+2]
        require([p["method"] for p in pair] == names[::1 if i%2==0 else -1], "Order changed")
        require(pair[0]["score"] == pair[1]["score"], "Risk changed within pair")
        for p in pair:
            require(p["id"]==case["id"] and 0 <= p["score"] <= 1, "ID or score error")
            require(all(math.isfinite(p[k]) and p[k] >= 0 for k in ("model_ms","rule_ms","combined_ms")),
                    "Bad timing")
            block = list(cases_to_rows(case, **{k:v for k,v in p.items() if k!="id"}))
            decisions = outcomes(parse(p["raw"]), p["score"])
            require([r["decision"] for r in block] == [decisions[a] for a in ARMS], "Decision mismatch")
            require(all(r["decision"] in ROUTES | {"REVIEW"} for r in block[1:]), "Boundary failure")
            rows.extend(block)
    for name, generated in (("results.csv",rows), ("summary.csv",aggregate(rows,names))):
        require(read_csv(folder/name)==[{k:str(v) for k,v in r.items()} for r in generated], name+" diverges")
    return f"{split}: {len(cases)} tickets, {len(evidence)} proposals, {len(rows)} decisions verified."


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path,nargs="?")
    args=parser.parse_args()
    if args.folder:
        print(check(args.folder))
    else:
        print("NumPy pilot:",audit(ROOT/"results/pilot"))
        pairs=paired(ROOT/"results/qwen",ROOT/"results/constrained")
        require(pairs==read_csv(ROOT/"results/constrained/paired.csv"), "Changed historical pairing")
        print("Original Qwen and exploratory replay verified.")
        for split in ("development","test"):
            print(check(ROOT/"results/iteration"/split))
