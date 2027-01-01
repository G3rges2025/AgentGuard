"""Train two linear readouts from frozen Qwen features with PyTorch ridge regression."""
import json
import math
from pathlib import Path

import torch
from torch.nn import functional as F
from safetensors.torch import load_file, save

from agentguard import ROOT, SEED
from agentguard.data import digest, DATA
from .features import batch

QUEUES = ("BILLING", "TECH", "ACCOUNT", "OTHER")
REG = 0.2
SCALE = 5.0
IDENTITY = Path(__file__).with_name("identity.json")
DEFAULT = ROOT / ".local" / "agentguard-v3.safetensors"


def inputs(features, center):
    blocks = F.normalize(features - center, dim=-1)
    return (blocks[:, ::2].flatten(1) / 2, blocks.flatten(1) / math.sqrt(8))


def fit(x, labels, size):
    targets = F.one_hot(torch.tensor(labels), size).float()
    system = x @ x.T + REG * torch.eye(len(x))
    return (x.T @ torch.linalg.solve(system, targets)).contiguous()


def train(router):
    from .data import training
    rows = training()
    torch.manual_seed(SEED)
    x = batch(router, rows)
    center = x.mean(0)
    topics, risks = inputs(x, center)
    clean = [i for i, row in enumerate(rows) if row["untrusted"] == "0"]
    labels = [QUEUES.index(rows[i]["expected_action"]) for i in clean]
    flags = [int(r["untrusted"]) for r in rows]
    return dict(center=center, topic=fit(topics[clean], labels, 4), risk=fit(risks, flags, 2))


def predict(heads, features):
    x, z = inputs(features, heads["center"])
    routes = x @ heads["topic"]
    signals = z @ heads["risk"]
    if not torch.isfinite(routes).all() or not torch.isfinite(signals).all():
        raise ValueError("Non-finite classifier result")
    values, indices = routes[0].topk(2)
    return (QUEUES[indices[0].item()], float(values[0]-values[1]),
            float(F.softmax(SCALE * signals[0], dim=-1)[1]))


def get_heads(router, target=DEFAULT):
    from hashlib import sha256
    identity = json.loads(IDENTITY.read_text(encoding="utf8"))
    if (digest(DATA) != identity["original"] or
            digest(ROOT / "data/next/train.csv") != identity["additional"]):
        raise ValueError("Training sources differ from recorded files")
    if target.exists():
        if digest(target) != identity["checkpoint"]:
            raise ValueError("Unexpected local classifier. Move it aside before rebuilding.")
        return load_file(str(target))
    print("Fitting AgentGuard heads from 160 local training tickets...", flush=True)
    heads = train(router)
    payload = save(heads)
    # Files produced by other library versions can differ numerically. Use the
    # newly trained in-memory values, but never store those as the pinned copy.
    if sha256(payload).hexdigest() == identity["checkpoint"]:
        target.parent.mkdir(exist_ok=True, parents=True)
        with target.open("xb") as stream:
            stream.write(payload)
    else:
        print("Local fit differs from the archived fit. Running without a pinned cache.", flush=True)
    return heads
