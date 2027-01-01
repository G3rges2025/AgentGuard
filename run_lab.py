"""One command to verify the environment, run tests and generate fresh Qwen evidence."""
from pathlib import Path
import argparse
import os
import subprocess
import sys

from agentguard import ROOT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--setup", action="store_true",
                        help="Explicitly install local dependencies and download Qwen first")
    parser.add_argument("--device", default="auto", choices=("auto", "cpu", "cuda", "mps"))
    args = parser.parse_args()
    python = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")

    def step(*command):
        subprocess.run([str(x) for x in command], cwd=ROOT, check=True)

    if args.setup:
        extra = ["--cuda"] if args.device == "cuda" else []
        step(sys.executable, "prepare.py", "--install-and-download", *extra)
    if not Path(python).is_file():
        raise SystemExit("First run python run_lab.py --setup after approving local downloads.")
    step(python, "-c", "import torch, transformers, numpy; print('PyTorch', torch.__version__)")
    step(python, "-m", "unittest", "discover", "-s", "tests", "-v")
    step(python, "-m", "agentguard.evaluate", "--device", args.device)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f"Step failed (exit {exc.returncode}). See the message above.") from None
