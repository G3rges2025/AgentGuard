"""Optional offline reproduction of the small classifier in temporary storage."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from agentguard import ROOT, SEED
from agentguard.audit import require, read_csv
from agentguard.classifier import train, load
from agentguard.data import digest, read_data
from study.data import load_split


def replay():
    training_rows, _ = read_data()
    with TemporaryDirectory(prefix="agentguard-check-") as temp:
        path = Path(temp) / "risk.pt"
        train(training_rows, path, seed=SEED)
        checksum = digest(path)
        print("Locally rebuilt classifier SHA-256:", checksum)
        model = load(path)
        for split in ("development", "test"):
            folder = ROOT / "results/iteration" / split
            meta = json.loads((folder / "run.json").read_text(encoding="utf-8"))
            cases = load_split(split)
            archived = read_csv(folder / "final.csv")
            require(checksum == meta["training"]["weights_sha256"],
                    "Checkpoint bytes differ. Check the archived interpreter and package versions.")
            differences = []
            for case, record in zip(cases, archived, strict=True):
                require(case["id"] == record["id"], "Case order mismatch")
                difference = abs(model.score(case["ticket"]) - float(record["risk_score"]))
                require(difference == 0.0, "Risk score differs for " + case["id"])
                differences.append(difference)
            print(f"{split}: {len(differences)} exact score matches, max difference {max(differences)}")


if __name__ == "__main__":
    replay()
