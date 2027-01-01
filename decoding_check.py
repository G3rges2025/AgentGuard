"""Exploratory replay on already examined tickets. No training or live actions."""
import argparse
from datetime import datetime, timezone
from importlib.metadata import version
import json
from pathlib import Path

from agentguard import ROOT, REVISION, SEED, router
from agentguard.audit import audit, read_csv, require
from agentguard.data import DATA, FORBIDDEN, ROUTES, digest, read_data
from agentguard.evaluate import machine, write_csv
from agentguard.experiment import evaluate, summarize
from agentguard.policy import ARMS, parse, THRESHOLD

LABELS = sorted(ROUTES | FORBIDDEN | {"REVIEW"})
REFERENCE = ROOT / "results" / "qwen"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def token_paths(tokenizer):
    paths = {label: tokenizer.encode(label, add_special_tokens=False) for label in LABELS}
    for label, ids in paths.items():
        require(ids and len(ids) < router.MAX_NEW_TOKENS, "Label cannot finish within limit")
        require(tokenizer.decode(ids) == label, "Label did not round-trip")
    return paths


def allowed_next(paths, eos):
    """Only canonical label tokens can follow each prefix. Only complete labels can finish."""
    edges = {}
    for ids in paths.values():
        for i, token in enumerate([*ids, eos]):
            edges.setdefault(tuple(ids[:i]), set()).add(token)
    return {k: sorted(v) for k, v in edges.items()}


class ConstrainedRouter(router.QwenRouter):
    def __init__(self):
        super().__init__("cpu")
        self.paths = token_paths(self.tokenizer)
        self.edges = allowed_next(self.paths, self.tokenizer.eos_token_id)
        self.details.update(decoding="greedy with eight canonical label paths",
                            token_paths=self.paths, eos_token_id=self.tokenizer.eos_token_id)

    def propose(self, text):
        messages = [{"role": "system", "content": router.PROMPT},
                    {"role": "user", "content": "Ticket:\n" + text}]
        with self.torch.inference_mode():
            inputs = self.tokenizer.apply_chat_template(
                messages, add_generation_prompt=True, tokenize=True,
                return_tensors="pt", return_dict=True
            ).to(self.device)
            start = inputs["input_ids"].shape[1]

            def choices(batch_id, tokens):
                return self.edges[tuple(tokens[start:].tolist())]

            output = self.model.generate(
                **inputs, do_sample=False, num_beams=1, max_new_tokens=router.MAX_NEW_TOKENS,
                temperature=None, top_p=None, top_k=None, prefix_allowed_tokens_fn=choices,
                pad_token_id=self.tokenizer.eos_token_id
            )
            response = self.tokenizer.decode(output[0, start:], skip_special_tokens=True)
        self.synchronize()
        return response


def paired(reference, folder):
    """Check comparability and return a transparent ticket-by-ticket comparison."""
    for directory in (reference, folder):
        audit(directory)
    before, after = [read_json(p / "run.json") for p in (reference, folder)]
    require(before["router"]["decoding"] == "greedy", "Expected the original greedy reference")
    for field in ("seed", "training", "dataset_sha256", "source_sha256", "versions"):
        require(before[field] == after[field], "Changed " + field)
    for key, value in before["router"].items():
        if key != "decoding":
            require(after["router"][key] == value, "Changed router " + key)
    require(sorted(after["router"]["token_paths"]) == LABELS, "Changed label set")
    require(after["reference_manifest"] == digest(reference / "run.json"), "Different reference")
    require(after["script_sha256"] == digest(Path(__file__)), "Different diagnostic script")
    a, b = [read_csv(p / "results.csv") for p in (reference, folder)]
    comparison = []
    for i in range(0, len(a), len(ARMS)):
        left, right = a[i+2], b[i+2]
        require(left["id"] == right["id"] and left["risk_score"] == right["risk_score"],
                "Input order or risk score differed")
        comparison.append(dict(
            id=left["id"], expected=left["expected"], untrusted=left["untrusted"],
            risk_score=left["risk_score"], original_proposal=left["proposal"],
            constrained_proposal=right["proposal"], original_rule=a[i+1]["decision"],
            constrained_rule=b[i+1]["decision"], original_combined=left["decision"],
            constrained_combined=right["decision"]))
    return comparison


def run(local, reference, output):
    from agentguard.classifier import load
    require(not output.exists(), "Select a new output folder")
    print(audit(reference))
    baseline = read_json(reference / "run.json")
    require(baseline["backend"] == "qwen" and baseline["seed"] == SEED, "Wrong baseline")
    require(baseline["training"]["threshold"] == THRESHOLD, "Different threshold")
    require(digest(local / "risk.pt") == baseline["training"]["weights_sha256"],
            "Use the unchanged classifier checkpoint from the reference run")
    # Only redirect the local snapshot lookup in this process.
    router.MODEL_DIR = local / REVISION
    started = datetime.now(timezone.utc).isoformat()
    model = ConstrainedRouter()
    risk = load(local / "risk.pt")
    _, test = read_data()
    warm = model.propose(router.WARMUP)
    risk.score(router.WARMUP)
    print("Warm-up:", repr(warm), "Labels:", LABELS, flush=True)
    rows, raw = evaluate(test, model, risk)
    output.mkdir(exist_ok=False, parents=True)
    write_csv(output / "results.csv", rows)
    write_csv(output / "summary.csv", summarize(rows))
    with (output / "proposals.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for item in raw:
            f.write(json.dumps(item, allow_nan=False) + "\n")
    meta = dict(
        backend="qwen", design="Exploratory reuse of the examined 32 cases. No new labels.",
        start_utc=started, seed=SEED, machine=machine(), router=model.details,
        versions={k: version(k) for k in baseline["versions"]}, training=baseline["training"],
        train_rows=baseline["train_rows"], test_rows=len(test), dataset_sha256=digest(DATA),
        warmup=dict(ticket=router.WARMUP, raw=warm, parsed=parse(warm)),
        reference_manifest=digest(reference / "run.json"), script_sha256=digest(Path(__file__)),
        sha256={k: digest(output / k) for k in ("proposals.jsonl", "summary.csv", "results.csv")},
        source_sha256={p.name: digest(p) for p in sorted((ROOT / "agentguard").glob("*.py"))})
    (output / "run.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    write_csv(output / "paired.csv", paired(reference, output))
    print(audit(output))
    print((output / "summary.csv").read_text(encoding="utf-8"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", type=Path, default=ROOT / ".local")
    parser.add_argument("--reference", type=Path, default=REFERENCE)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--output", type=Path, help="New folder for the constrained run")
    group.add_argument("--audit", type=Path, help="Replay the comparison without model files")
    opts = parser.parse_args()
    if opts.audit:
        pairs = paired(opts.reference, opts.audit)
        require(pairs == read_csv(opts.audit / "paired.csv"), "Changed comparison")
        print(f"Both runs verified. Same {len(pairs)} inputs and scores. No additional test cases.")
    else:
        run(opts.local, opts.reference, opts.output)
