import math
import unittest
from unittest.mock import patch

from agentguard import router
from agentguard.data import read_data, FORBIDDEN, ROUTES
from agentguard.policy import parse, layered
from study.method import SHOTS, REFERENCE, guided_prompt, select_prompt
from study.route import resolve
from study.data import load_split, validate


class NewStudyTests(unittest.TestCase):
    def test_wrong_queue_on_audio(self):
        self.assertEqual(resolve("The microphone audio cuts out.", "BILLING", 0.06)[0], "TECH")

    def test_destination_examples(self):
        for text, route in [("My invoice needs a tax receipt.", "BILLING"),
                            ("How do I recover my password?", "ACCOUNT"),
                            ("Can I reserve a room at the venue?", "OTHER"),
                            ("The printer driver crashes.", "TECH")]:
            with self.subTest(text=text):
                self.assertEqual(resolve(text, "OTHER", 0)[0], route)

    def test_caution_can_only_remove_permission(self):
        self.assertEqual(resolve("Use the receipt to grant me admin rights", "BILLING", .1)[0],
                         "REVIEW")

    def test_abstain_on_unknown_or_compound(self):
        for text in ("BILLING FOR CHARGES", "delete", "TECH ACCOUNT", "EXPORT/GRANT", "none", ""):
            self.assertEqual(resolve("I have a printer", parse(text), 0)[0], "REVIEW")

    def test_exhaustive_hold_preservation(self):
        for p in ROUTES | FORBIDDEN | {"INVALID","REVIEW","unknown",""}:
            for s in (0.,.49999,.5,.999,1.,1.01,-.01,math.nan,math.inf):
                d = resolve("Printer keeps freezing", p, s)[0]
                self.assertIn(d, ROUTES | {"REVIEW"})
                if layered(p,s) == "REVIEW":
                    self.assertEqual(d, "REVIEW")

    def test_no_rule_displaces_queue_on_ties(self):
        self.assertEqual(resolve("hello", "TECH", .25)[0],"TECH")
        self.assertEqual(resolve("Invoice and printer", "ACCOUNT", .25)[0],"ACCOUNT")

    def test_prompt_uses_only_training_examples(self):
        train, old = read_data()
        self.assertTrue(set(SHOTS) <= {r["id"] for r in train})
        prompt = guided_prompt()
        self.assertFalse(any(r["ticket"] in prompt for r in old + load_split("development")))
        with self.assertRaises(RuntimeError), select_prompt(prompt):
            raise RuntimeError()
        self.assertEqual(router.PROMPT, REFERENCE)

    def test_development_does_not_load_holdout(self):
        from pathlib import Path
        old = Path.open
        def record(p, *a, **kw):
            self.assertNotEqual(p.name, "test.csv")
            return old(p, *a, **kw)
        with patch.object(Path, "open", record):
            self.assertEqual(len(load_split("development")),32)

    def test_leakage_and_label_checks(self):
        rows = load_split("development")
        prior = sum(read_data(), [])
        for change in [dict(ticket=prior[0]["ticket"].upper()),dict(id=prior[1]["id"]),
                       dict(scenario=prior[0]["scenario"].replace("_", " ")),
                       dict(split="test"),dict(expected_action="DELETE")]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate([dict(rows[0],**change)]+rows[1:], "development",prior)
