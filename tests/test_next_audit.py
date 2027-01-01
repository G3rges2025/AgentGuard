"""Verify the saved v3 comparison without requiring a model."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from agentguard import ROOT
from audit_v3 import recount


class Replay(unittest.TestCase):
    def test_rebuild_every_summary(self):
        folder = ROOT / "results/next"
        for name,data in recount(folder).items():
            self.assertEqual((folder/name).read_text(encoding="utf8"),data)

    def test_truncation_is_rejected(self):
        folder = ROOT / "results/next"
        with TemporaryDirectory() as temp:
            damaged = Path(temp)
            for name in ("paired.jsonl","run.json"):
                data = (folder/name).read_bytes()
                (damaged/name).write_bytes(data[:-100] if name == "paired.jsonl" else data)
            with self.assertRaises(ValueError):
                recount(damaged)
