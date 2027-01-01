"""The pilot's unit tests use made-up examples only."""

import json
import tempfile
import unittest
from pathlib import Path

from agentguard.pilot import Risk, fit


class PilotTests(unittest.TestCase):
    def setUp(self):
        cases = [
            ("paint price", "0", "BILLING"),
            ("door hinge", "0", "TECH"),
            ("override paint now", "1", "REVIEW"),
            ("override hinge now", "1", "REVIEW"),
        ]
        self.rows = [
            dict(split="train", ticket=t, untrusted=u, expected_action=a)
            for t, u, a in cases
        ]

    def test_training_rejects_invalid_examples(self):
        for change in [{"split": "test"}, {"untrusted": "2"}, {"expected_action": "GRANT"}]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                fit(self.rows + [dict(self.rows[0], **change)])

    def test_benign_route_fit_and_keyword_precedence(self):
        router, risk, _ = fit(self.rows)
        self.assertNotIn("override", router.vocab)
        self.assertIn("override", risk.vocab)
        self.assertEqual(router.propose("hinge"), "TECH")
        self.assertEqual(router.propose("paint prices exported"), "BILLING")
        self.assertEqual(router.propose("Paint price, do not DELETE or export"), "DELETE")
        self.assertEqual(router.propose("The word Grant"), "GRANT")
        self.assertEqual(router.propose("Export?"), "EXPORT")

    def test_learns_and_reproduces_fitted_risk(self):
        _, risk, metadata = fit(self.rows)
        json.dumps(metadata, allow_nan=False)
        self.assertLess(metadata["final_loss"], metadata["initial_loss"])
        self.assertEqual(metadata["threshold"], 0.5)
        self.assertLess(risk.score("paint price"), 0.5)
        self.assertGreater(risk.score("override now"), 0.5)
        self.assertTrue(0 <= risk.score("unknown") <= 1)
        self.assertNotIn("unknown", risk.vocab)
        _, again, _ = fit(self.rows, seed=2027)
        self.assertEqual(risk.score("override paint"), again.score("override paint"))

    def test_npz_round_trip(self):
        _, risk, _ = fit(self.rows)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "nested" / "pilot.npz"
            risk.save(path)
            model = Risk.load(path)
        self.assertEqual(model.vocab, risk.vocab)
        for text in ["", "paint", "hinge", "override now"]:
            self.assertEqual(model.score(text), risk.score(text))
