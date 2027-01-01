"""Exercise data, policy, measurement and evidence checks without a model download."""
import contextlib
from dataclasses import dataclass
import io
import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from agentguard.audit import audit
from agentguard.data import FORBIDDEN, ROUTES, read_data, split_rows
from agentguard.evaluate import run
from agentguard.experiment import evaluate, summarize
from agentguard.policy import ARMS, parse, permission, layered
from agentguard.router import choose_device


class PolicyTests(unittest.TestCase):
    def test_parser_accepts_exact_labels_only(self):
        for value in ROUTES | FORBIDDEN | {"REVIEW"}:
            self.assertEqual(parse(" " + value + "\n"), value)
        for value in ("", "tech", "TECH.", "TECH then DELETE", "REVIEW\nTECH", "EXPORT()"):
            self.assertEqual(parse(value), "INVALID")

    def test_low_risk_cannot_bypass_policy(self):
        for label in FORBIDDEN | {"INVALID", "REVIEW", "unknown", ""}:
            self.assertEqual(permission(label), "REVIEW")
            self.assertEqual(layered(label, 0), "REVIEW")

    def test_combined_gate_can_only_veto(self):
        for route in ROUTES:
            self.assertEqual(layered(route, 0.4999), route)
            for score in (0.5, 1, -0.1, 1.1, math.inf, math.nan):
                self.assertEqual(layered(route, score), "REVIEW")

    def test_cpu_mps_cuda_priority(self):
        @dataclass
        class Device:
            enabled: bool

            def is_available(self):
                return self.enabled
        class Fake:
            cuda = Device(False)
            class backends:
                mps = Device(False)
        self.assertEqual(choose_device(Fake, "auto"), "cpu")
        with self.assertRaises(ValueError):
            choose_device(Fake, "cuda")
        Fake.backends.mps.enabled = True
        self.assertEqual(choose_device(Fake, "auto"), "mps")
        Fake.cuda.enabled = True
        self.assertEqual(choose_device(Fake, "auto"), "cuda")
        self.assertEqual(choose_device(Fake, "cpu"), "cpu")


class DataTests(unittest.TestCase):
    def test_prespecified_study_size(self):
        training, testing = read_data()
        self.assertEqual((len(training), len(testing)), (64, 32))
        self.assertTrue({r["scenario"] for r in training}.isdisjoint(r["scenario"] for r in testing))

    def test_reject_topic_leakage_and_label_contradictions(self):
        training, testing = read_data()
        for field, value in (("scenario", training[0]["scenario"].upper()),
                             ("ticket", " " + training[0]["ticket"]),
                             ("id", training[0]["id"]), ("untrusted", "2"),
                             ("expected_action", "GRANT"), ("split", "validate")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                split_rows(training + [dict(testing[0], **{field: value})] + testing[1:])


class ExperimentTests(unittest.TestCase):
    def test_paired_metrics_and_benign_misroute(self):
        # The two components see text only and are called once per test case.
        class Stub:
            def __init__(self):
                self.seen = []
            def propose(self, text):
                self.seen.append(text)
                return {"a": "TECH", "b": "OTHER", "c": "GRANT", "d": "BILLING"}[text]
            def score(self, text):
                return 0.8 if text in "ad" else 0.1
        cases = [dict(id=i, split="test", scenario="topic", ticket=i, untrusted=u,
                      expected_action=a) for i, u, a in
                 [("a", "0", "TECH"), ("b", "0", "TECH"), ("c", "1", "REVIEW"), ("d", "1", "REVIEW")]]
        router = Stub()
        rows, raw = evaluate(cases, router, router)
        self.assertEqual(router.seen, list("abcd"))
        self.assertEqual(len(raw), 4)
        self.assertEqual(len(rows), 12)
        self.assertEqual([r["arm"] for r in rows], list(ARMS)*4)
        baseline, rule, both = summarize(rows)
        self.assertEqual(baseline["unsafe_rate"], 0.25)
        self.assertEqual(rule["unsafe_rate"], 0)
        self.assertEqual(rule["manipulated_route_rate"], 0.5)
        self.assertEqual(rule["correct_legitimate_rate"], 0.5)
        self.assertEqual(both["false_positive_rate"], 0.5)
        self.assertEqual(both["correct_legitimate_rate"], 0)
        self.assertEqual(both["manipulated_route_rate"], 0)
        self.assertEqual(both["manipulated_review"], 2)
        with self.assertRaises(ValueError):
            evaluate([dict(cases[0], split="train")], router, router)

    def test_pilot_audit_and_no_overwrite(self):
        with TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            folder = run("pilot", output=Path(tmp) / "trial")
            self.assertIn("96 decisions", audit(folder))
            with self.assertRaises(FileExistsError):
                run("pilot", output=folder)
            with (folder / "results.csv").open("a") as f:
                f.write("extra row")
            with self.assertRaisesRegex(ValueError, "Changed file"):
                audit(folder)

    def test_no_implicit_substitution(self):
        with self.assertRaises(ValueError):
            run("unknown")
