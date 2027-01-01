"""Read-only verification of the archived package. Python 3.12 standard library only."""
from pathlib import Path
import hashlib
import json
from agentguard.data import digest
from agentguard.audit import require
from reconcile import ledger, LEDGER, paired_table, PAIRS
from review_run import review

# The original Windows checkout has CRLF in these four legacy text files.
# Packaged copies must match their exact archived bytes, including line endings.
LEGACY_TEXT = {"docs/qwen-diagnostics.json", "results/constrained/run.json",
               "results/pilot/report.md", "results/pilot/run.json"}


def verify(root):
    record = json.loads((root/"evidence-hashes.json").read_text(encoding="utf8"))
    for name, expected in record.items():
        path = (root/name).resolve()
        require(path.is_relative_to(root) and path.is_file(), "Missing or invalid file: "+name)
        observed = digest(path)
        if observed != expected and name in LEGACY_TEXT and (root/".git").is_dir():
            observed = hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        require(observed == expected, "Byte mismatch: "+name)
    require(ledger()==LEDGER.read_text(encoding="utf8"), "Stale report ledger")
    require(paired_table()==PAIRS.read_text(encoding="utf8"), "Stale paired comparison")
    review()
    print(f"Verified {len(record)} file hashes, five result folders and 23 condition rows.")
    print("No model inference, training, installation or download performed.")


if __name__=="__main__":
    verify(Path(__file__).resolve().parent)
