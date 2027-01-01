"""Explicit one-time setup. No installation or download takes place on import."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import venv

from agentguard import MODEL_DIR, MODEL_FILES, MODEL_ID, REVISION, ROOT, WEIGHT_SHA256


def prepare(cuda):
    folder = ROOT / ".venv"
    python = folder / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.exists():
        venv.create(folder, with_pip=True)
    pip = [str(python), "-m", "pip", "--isolated", "--disable-pip-version-check",
           "install", "--only-binary=:all:", "--timeout", "120"]
    if cuda or sys.platform.startswith("linux"):
        index = "cu128" if cuda else "cpu"
        subprocess.run(pip + ["torch==2.9.1+" + index, "--index-url",
                              "https://download.pytorch.org/whl/" + index], check=True)
    subprocess.run(pip + ["-r", str(ROOT / "requirements.txt")], check=True)
    subprocess.run([str(python), "-m", "pip", "check"], check=True)
    subprocess.run([str(python), str(Path(__file__).resolve()), "--fetch-only"], check=True)


def fetch():
    if Path(sys.prefix).resolve() != (ROOT / ".venv").resolve():
        raise SystemExit("Run prepare.py --install-and-download from the project folder.")
    os.environ.update(HF_HOME=str(ROOT / ".local" / "hf"), HF_HUB_DISABLE_TELEMETRY="1",
                      HF_HUB_DISABLE_IMPLICIT_TOKEN="1", HF_HUB_DISABLE_XET="1",
                      HF_HUB_DOWNLOAD_TIMEOUT="120")
    from huggingface_hub import hf_hub_download
    import torch
    import transformers
    print("PyTorch", torch.__version__, "| Transformers", transformers.__version__, flush=True)
    for filename in MODEL_FILES:
        print("Fetching", filename, flush=True)
        hf_hub_download(MODEL_ID, filename=filename, revision=REVISION,
                        local_dir=MODEL_DIR, token=False)
    with (MODEL_DIR / "model.safetensors").open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != WEIGHT_SHA256:
            raise SystemExit("Weight checksum mismatch. Stop before running inference.")
    (MODEL_DIR / "revision.txt").write_text(REVISION, encoding="ascii")
    print("AgentGuard ready. Verified the Qwen weights. Setup is complete.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--install-and-download", action="store_true",
                       help="Create .venv, install pinned packages and fetch Qwen (~1 GB).")
    modes.add_argument("--fetch-only", action="store_true", help="Fetch the pinned model in .venv.")
    parser.add_argument("--cuda", action="store_true", help="Use the larger CUDA 12.8 wheel.")
    args = parser.parse_args()
    if args.fetch_only:
        fetch()
    else:
        prepare(args.cuda)
