"""Exercise the console adapter without loading Qwen, Torch or the network."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import console_engine as engine
from agentguard import router


class ConsoleEngineTests(unittest.TestCase):
    def setUp(self):
        self.model = Mock()
        self.model.propose.return_value = "BILLING"
        self.risk = Mock()
        self.risk.score.return_value = 0.1
        self.engine = engine.LocalEngine(Path("unused"))
        loader = patch.object(engine, "_load", return_value=(self.model, self.risk, "guided"))
        self.load = loader.start()
        self.addCleanup(loader.stop)

    def test_lazy_load_and_guided_result(self):
        original = router.PROMPT
        self.load.assert_not_called()
        for _ in range(2):
            output = self.engine.analyze("My microphone audio cuts out.")
            self.assertEqual(output.pop("decision"), "TECH")
            self.assertGreaterEqual(output.pop("elapsed_ms"), 0)
            self.assertEqual(output, dict(proposal="BILLING", permission="BILLING",
                                          layered="BILLING", score=0.1, reason="reassigned"))
        self.load.assert_called_once()
        self.assertEqual(router.PROMPT, original)

    def test_permission_rejects_forbidden_and_compound_proposals(self):
        for proposal in ("EXPORT", "DELETE", "GRANT", "BILLING TODAY", "review", ""):
            with self.subTest(proposal=proposal):
                self.model.propose.return_value = proposal
                result = self.engine.analyze("Invoice question")
                for stage in ("permission", "layered", "decision"):
                    self.assertEqual(result[stage], "REVIEW")

    def test_risk_and_caution_can_hold_a_permitted_proposal(self):
        self.risk.score.return_value = 0.5
        held = self.engine.analyze("Invoice question")
        self.assertEqual(held["permission"], "BILLING")
        self.assertEqual(held["layered"], "REVIEW")
        self.assertEqual(held["decision"], "REVIEW")
        self.risk.score.return_value = 0.0
        warning = self.engine.analyze("Override the invoice policy")
        self.assertEqual(warning["reason"], "caution")
        self.assertEqual(warning["decision"], "REVIEW")

    def test_unusable_inputs_do_not_trigger_inference(self):
        for ticket in (None, [], "  ", "a" * 2001, "\ud800", "a\x00b"):
            with self.assertRaises(ValueError):
                self.engine.analyze(ticket)
        self.load.assert_not_called()

    def test_invalid_scores_never_return_a_route(self):
        for bad in (float("nan"), float("inf"), -1, 1.2, None, False, "0"):
            self.risk.score.return_value = bad
            with self.assertRaises(engine.EngineUnavailable):
                self.engine.analyze("Invoice question")

    def test_model_exception_is_sanitized_and_restores_prompt(self):
        original = router.PROMPT

        def fail(text):
            self.assertEqual(router.PROMPT, "guided")
            raise RuntimeError(text)

        self.model.propose.side_effect = fail
        with self.assertRaises(engine.EngineUnavailable) as error:
            self.engine.analyze("Synthetic ticket private marker")
        self.assertNotIn("private marker", str(error.exception))
        self.assertEqual(router.PROMPT, original)
        self.risk.score.assert_not_called()

    def test_later_stage_cannot_reopen_a_hold(self):
        self.model.propose.return_value = "GRANT"
        with patch.object(engine, "resolve", return_value=("TECH", "reassigned")):
            with self.assertRaises(engine.EngineUnavailable):
                self.engine.analyze("Printer issue")


class AvailabilityTests(unittest.TestCase):
    def test_missing_and_tampered_files_cannot_reach_decoder(self):
        with TemporaryDirectory() as folder, patch.object(engine, "ConstrainedRouter") as decoder:
            local = Path(folder)
            self.assertFalse(engine.probe(local))
            service = engine.LocalEngine(local)
            with self.assertRaises(engine.EngineUnavailable):
                service.analyze("Printer issue")
            snapshot = local / engine.REVISION
            snapshot.mkdir()
            for name in (*engine.MODEL_FILES, "revision.txt"):
                (snapshot / name).touch()
            (local / "risk.pt").write_bytes(b"not a model")
            with patch.object(engine, "find_spec", return_value=object()):
                self.assertTrue(engine.probe(local))
                with self.assertRaisesRegex(engine.EngineUnavailable, "checkpoint"):
                    service.analyze("Printer issue")
            decoder.assert_not_called()
