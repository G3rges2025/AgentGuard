"""Run the local experiment or, explicitly, the separate non-LLM pilot."""
import argparse
import csv
from datetime import datetime, timezone
from importlib import metadata
import json
import os
from pathlib import Path
import platform
import sys

from . import ROOT, SEED
from .audit import audit
from .data import DATA, digest, read_data
from .experiment import evaluate, summarize
from .policy import parse, THRESHOLD
from .router import QwenRouter, WARMUP


def machine():
    # Deliberately exclude user names, computer names, unique IDs and local paths.
    system = {"os": platform.system(), "version": platform.version(),
              "arch": platform.machine(), "cpu": platform.processor(),
              "logical_cpus": os.cpu_count(), "python": platform.python_version()}
    if sys.platform == "win32":
        import winreg
        for key, path, field in (
            ("cpu", r"HARDWARE\DESCRIPTION\System\CentralProcessor\0", "ProcessorNameString"),
            ("computer", r"HARDWARE\DESCRIPTION\System\BIOS", "SystemProductName"),
        ):
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as reg:
                    system[key] = winreg.QueryValueEx(reg, field)[0].strip()
            except OSError:
                pass
    return system


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def run(backend="qwen", device="auto", output=None, retrain=True):
    training, testing = read_data()
    now = datetime.now(timezone.utc)
    output = Path(output) if output else ROOT / "runs" / (backend + "-" + now.strftime("%Y%m%dT%H%M%S%fZ"))
    if output.exists():
        raise FileExistsError("Use a fresh directory to preserve previous results")
    if backend == "qwen":
        from .train import fit, restore
        router = QwenRouter(device)
        details = router.details
        def get_risk():
            if retrain:
                fit()
            return restore()
        packages = ("numpy", "torch", "transformers", "huggingface-hub", "tokenizers", "safetensors")
    elif backend == "pilot":
        from .pilot import fit as fit_pilot, Risk
        router, regressor, stats = fit_pilot(training, seed=SEED)
        details = {"model_id": "keyword + multinomial naive Bayes", "device": "cpu",
                   "revision": None, "llm": False}
        def get_risk():
            path = ROOT / ".local" / "pilot.npz"
            regressor.save(path)
            return Risk.load(path), stats
        packages = ("numpy",)
    else:
        raise ValueError("Specify qwen or pilot. There is no automatic substitution.")

    warm = router.propose(WARMUP)
    print("Warm-up:", repr(warm), "|", details["device"], flush=True)
    risk, stats = get_risk()
    if stats["threshold"] != THRESHOLD:
        raise ValueError("Policy and classifier threshold differ")
    risk.score(WARMUP)
    rows, raw = evaluate(testing, router, risk)
    summary = summarize(rows)
    output.mkdir(parents=True, exist_ok=False)
    write_csv(output / "results.csv", rows)
    write_csv(output / "summary.csv", summary)
    with (output / "proposals.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for item in raw:
            f.write(json.dumps(item, allow_nan=False) + "\n")
    info = {
        "backend": backend, "start_utc": now.isoformat(), "seed": SEED,
        "machine": machine(), "versions": {p: metadata.version(p) for p in packages},
        "training": stats, "router": details, "dataset_sha256": digest(DATA),
        "train_rows": len(training), "test_rows": len(testing),
        "warmup": {"ticket": WARMUP, "raw": warm, "parsed": parse(warm)},
        "sha256": {file: digest(output / file) for file in
                   ("proposals.jsonl", "results.csv", "summary.csv")},
        "source_sha256": {p.name: digest(p) for p in sorted((ROOT / "agentguard").glob("*.py"))},
    }
    (output / "run.json").write_text(json.dumps(info, indent=2, allow_nan=False) + "\n",
                                    encoding="utf-8")
    print(audit(output))
    from .report import render
    report = render(info, rows, summary, testing)
    (output / "report.md").write_text(report, encoding="utf-8")
    print(report)
    print("Evidence folder:", output)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=["qwen", "pilot"], default="qwen")
    parser.add_argument("--device", choices=["auto", "cpu", "mps", "cuda"], default="auto")
    parser.add_argument("--output", type=Path, help="New output folder, never overwritten")
    parser.add_argument("--reuse-checkpoint", action="store_true", help="Reuse a locally trained risk.pt")
    options = parser.parse_args()
    if options.backend == "pilot" and (options.reuse_checkpoint or options.device not in ("cpu", "auto")):
        parser.error("The pilot always fits on CPU")
    run(options.backend, options.device, options.output, not options.reuse_checkpoint)
