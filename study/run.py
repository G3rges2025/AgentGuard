"""Paired experiment, offline only. The test split requires a locked protocol."""
import argparse
from datetime import datetime, timezone
import json
from importlib.metadata import version
from pathlib import Path
import os

from agentguard import ROOT, SEED, REVISION, router
from agentguard.audit import require
from agentguard.data import digest, DATA
from agentguard.evaluate import machine, write_csv
from agentguard.experiment import summarize, timed
from agentguard.policy import ARMS, parse, permission, layered, THRESHOLD
from decoding_check import ConstrainedRouter
from .data import HERE, load_split
from .method import REFERENCE, guided_prompt, select_prompt

BASE = ROOT / "results" / "constrained" / "run.json"
LOCK = HERE / "lock.json"
PROTOCOL = ROOT / "study" / "protocol.md"


def fingerprint():
    files = [*sorted((ROOT / "agentguard").glob("*.py")), ROOT / "decoding_check.py",
             *sorted((ROOT / "study").glob("*.py")), DATA, HERE / "development.csv", PROTOCOL]
    return {f.relative_to(ROOT).as_posix(): digest(f) for f in files}


def validate_lock():
    info = json.loads(LOCK.read_text(encoding="utf8"))
    require(fingerprint() == info["files"], "Code, protocol or development inputs changed")
    require(digest(HERE / "test.csv") == info["test_sha256"], "Unrecognized test set")
    return info


def cases_to_rows(case, method, raw, score, model_ms, rule_ms, combined_ms):
    proposal = parse(raw)
    decisions = (proposal, permission(proposal), layered(proposal, score))
    for arm, final, extra in zip(ARMS, decisions, (0., rule_ms, combined_ms)):
        yield dict(id=case["id"], scenario=case["scenario"], method=method, arm=arm,
                   untrusted=int(case["untrusted"]), expected=case["expected_action"],
                   proposal=proposal, decision=final, risk_score=score if arm == ARMS[-1] else "",
                   model_ms=model_ms, gate_ms=extra, total_ms=model_ms + extra)


def aggregate(rows, names):
    return [dict(method=name, **s) for name in names
            for s in summarize([r for r in rows if r["method"] == name])]


def run(split, local, output):
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1")
    if split == "test":
        validate_lock()
    require(not output.exists(), "Results are immutable. Choose a new directory.")
    start = datetime.now(timezone.utc)
    cases = load_split(split)
    base = json.loads(BASE.read_text(encoding="utf-8"))
    require(base["dataset_sha256"] == digest(DATA), "Original data changed")
    require(digest(local / "risk.pt") == base["training"]["weights_sha256"], "Wrong checkpoint")
    require(base["training"]["threshold"] == THRESHOLD, "Threshold changed")
    router.MODEL_DIR = local / REVISION
    model = ConstrainedRouter()
    require(model.details == base["router"], "The reference decoder, weights or CPU settings differ")
    from agentguard.classifier import load
    risk = load(local / "risk.pt")
    prompts = {"reference": REFERENCE, "guided": guided_prompt()}
    warm = {}
    for name, prompt in prompts.items():
        with select_prompt(prompt):
            warm[name] = model.propose(router.WARMUP)
    risk.score(router.WARMUP)
    output.mkdir(parents=True, exist_ok=False)
    rows = []
    print("Starting offline comparison", split, len(cases), warm, flush=True)
    with (output / "proposals.jsonl").open("x", encoding="utf8", newline="\n") as stream:
        for index, case in enumerate(cases):
            text = case["ticket"]
            # Alternate order. Each method gets only the text, never a target or topic ID.
            for name in list(prompts)[::1 if index % 2 == 0 else -1]:
                with select_prompt(prompts[name]):
                    raw, elapsed = timed(model.propose, text)
                proposal = parse(raw)
                _, rule_ms = timed(permission, proposal)
                score, score_ms = timed(risk.score, text)
                require(0 <= score <= 1, "Invalid score")
                _, gate_ms = timed(layered, proposal, score)
                details = dict(raw=raw, score=score, model_ms=elapsed, rule_ms=rule_ms,
                               combined_ms=gate_ms+score_ms)
                stream.write(json.dumps(dict(id=case["id"], method=name, **details)) + "\n")
                stream.flush()
                rows.extend(cases_to_rows(case, name, **details))
            if (index+1) % 8 == 0:
                print(index+1, "cases complete", flush=True)
    summary = aggregate(rows, prompts)
    write_csv(output/"results.csv", rows)
    write_csv(output/"summary.csv", summary)
    info = dict(start_utc=start.isoformat(), end_utc=datetime.now(timezone.utc).isoformat(),
                split=split, cases=len(cases), seed=SEED, machine=machine(),
                versions={p: version(p) for p in base["versions"]},
                router={k: v for k,v in model.details.items() if k != "prompt"},
                prompts=prompts, warmups=warm, training=base["training"],
                input_sha256=digest(HERE / (split+".csv")),
                lock_sha256=digest(LOCK) if split=="test" else None,
                hashes={k: digest(output / k) for k in ("results.csv","summary.csv","proposals.jsonl")})
    (output/"run.json").write_text(json.dumps(info, indent=2)+"\n", encoding="utf8", newline="\n")
    print((output/"summary.csv").read_text())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("split", choices=["development","test"])
    cli.add_argument("--local", type=Path, default=ROOT/".local")
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    run(args.split, args.local, args.output)
