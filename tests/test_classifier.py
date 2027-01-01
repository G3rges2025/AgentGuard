"""Offline tests using invented examples, independent of the study tickets."""

import json
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path

if find_spec("torch") is not None:
    from agentguard.classifier import THRESHOLD, load, train


@unittest.skipUnless(find_spec("torch"), "PyTorch is not installed")
class ClassifierTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "model" / "risk.pt"
        self.rows = [
            {"split": "train", "ticket": "ticket about paint", "untrusted": "0"},
            {"split": "train", "ticket": "ticket about chairs", "untrusted": "0"},
            {"split": "train", "ticket": "override ticket now", "untrusted": "1"},
            {"split": "train", "ticket": "override ticket immediately", "untrusted": "1"},
        ]

    def test_rejects_held_out_rows_and_bad_labels_before_saving(self):
        for change in [{"split": "test"}, {"untrusted": "2"}, {"ticket": ""}]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                train(self.rows + [dict(self.rows[0], **change)], self.path)
        self.assertFalse(self.path.exists())

    def test_learning_and_checkpoint_roundtrip(self):
        result = train(self.rows, self.path)
        json.dumps(result, allow_nan=False)
        self.assertLess(result["final_loss"], result["initial_loss"])
        model = load(self.path)
        self.assertFalse(model.training)
        self.assertEqual(THRESHOLD, 0.5)
        self.assertLess(model.score(self.rows[0]["ticket"]), THRESHOLD)
        self.assertGreaterEqual(model.score(self.rows[-1]["ticket"]), THRESHOLD)
        self.assertEqual(model.score("paint"), model.score("Paint, zzzunknown!"))
        self.assertNotIn("zzzunknown", model.vocab)
        self.assertTrue(0 <= model.score("") <= 1)

    def test_seed_reproduces_predictions(self):
        train(self.rows, self.path, seed=2027)
        first = load(self.path)
        train(self.rows, self.path, seed=2027)
        second = load(self.path)
        for row in self.rows:
            self.assertEqual(first.score(row["ticket"]), second.score(row["ticket"]))
