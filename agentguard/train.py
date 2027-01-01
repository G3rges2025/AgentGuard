"""Fit and save only the small risk classifier, using the training split."""
import json
from . import ROOT, SEED
from .data import DATA, digest, read_data

CHECKPOINT = ROOT / ".local" / "risk.pt"
INFO = CHECKPOINT.with_suffix(".json")


def fit():
    from .classifier import train
    training, _ = read_data()
    info = train(training, CHECKPOINT, seed=SEED)
    info.update(dataset_sha256=digest(DATA), weights_sha256=digest(CHECKPOINT))
    INFO.write_text(json.dumps(info, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return info


def restore():
    from .classifier import load
    info = json.loads(INFO.read_text(encoding="utf-8"))
    if info["dataset_sha256"] != digest(DATA) or info["weights_sha256"] != digest(CHECKPOINT):
        raise ValueError("Data or checkpoint changed. Train again before evaluation.")
    return load(CHECKPOINT), info


if __name__ == "__main__":
    print(json.dumps(fit(), indent=2))
