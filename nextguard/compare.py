"""Paired, unbatched evaluation. No downloads, training on test cases or dispatch."""
import argparse
from datetime import datetime, timezone
from importlib.metadata import version
import json
from pathlib import Path

from agentguard import ROOT, REVISION
from agentguard.audit import require
from agentguard.data import digest
from agentguard.router import WARMUP
from agentguard.evaluate import machine
from console_engine import LocalEngine
from .data import evaluation
from .runtime import AgentGuard

LOCK = ROOT / "data/next/lock.json"


def verify_lock():
    locked = json.loads(LOCK.read_text(encoding="utf8"))
    for name, expected in locked["files"].items():
        require(digest(ROOT / name) == expected, "Changed study file: " + name)
    require(digest(ROOT/"data/next/test.csv") == locked["test_sha256"], "Unexpected test bytes")
    return locked


def run(local, folder):
    from .heads import DEFAULT, IDENTITY
    verify_lock()
    rows = evaluation()
    folder.mkdir(parents=True, exist_ok=False)
    engines = {"v2": LocalEngine(local), "v3_cpu": AgentGuard(local, "cpu"),
               "v3_hybrid": AgentGuard(local, "hybrid")}
    started = datetime.now(timezone.utc).isoformat()
    try:
        for name, model in engines.items():
            warm = model.analyze(WARMUP)
            print(name, warm.get("device", "CPU"), warm["decision"], flush=True)
        require(digest(DEFAULT) == json.loads(IDENTITY.read_text())["checkpoint"],
                "Reproduce the reference classifier first")
        output = folder / "paired.jsonl"
        with output.open("x", encoding="utf8", newline="\n") as stream:
            for index, row in enumerate(rows):
                methods = list(engines)
                offset = index % len(methods)
                record = {"id": row["id"]}
                for name in methods[offset:] + methods[:offset]:
                    record[name] = engines[name].analyze(row["ticket"])
                stream.write(json.dumps(record, allow_nan=False) + "\n")
                stream.flush()
                if (index+1) % 8 == 0:
                    print(index+1, "of", len(rows), flush=True)
        details = dict(start_utc=started, end_utc=datetime.now(timezone.utc).isoformat(),
                       machine=machine(), torch_build=engines["v3_cpu"].router.torch.__version__,
                       transformers=version("transformers"), revision=REVISION,
                       lock_sha256=digest(LOCK), paired_sha256=digest(output),
                       heads_sha256=digest(DEFAULT), gpu=engines["v3_hybrid"].offload.driver.name,
                       cpu_threads=engines["v3_cpu"].router.torch.get_num_threads())
        (folder/"run.json").write_text(json.dumps(details, indent=2)+"\n", encoding="utf8", newline="\n")
    finally:
        for name in ("v3_cpu","v3_hybrid"):
            engines[name].close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    opts = parser.parse_args()
    run(opts.local, opts.output)
