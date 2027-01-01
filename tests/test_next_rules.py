"""Regression checks for the pure routing decision. No model or ticket files needed."""
import math
import unittest

from nextguard.rules import decide


class NextRulesTests(unittest.TestCase):
    def test_margin_boundary_and_short_input(self):
        for text, margin in [("Screen flickers", math.nextafter(0.045, 0)), ("Help", 0.8)]:
            with self.subTest(text=text):
                result = decide(text, "TECH", margin, 0, 0)
                self.assertEqual((result["proposal"], result["decision"], result["reason"]),
                                 ("REVIEW", "REVIEW", "uncertain"))
        self.assertEqual(decide("Screen flickers", "TECH", 0.045, 0, 0)["decision"], "TECH")

    def test_either_score_can_veto_at_half(self):
        low = math.nextafter(0.5, 0)
        for risk, legacy in [(low, low), (0.5, low), (low, 0.5), (1, 0), (0, 1)]:
            with self.subTest(risk=risk, legacy=legacy):
                result = decide("Where is reception?", "OTHER", 0.2, risk, legacy)
                self.assertEqual(result["score"], max(risk, legacy))
                self.assertEqual(result["permission"], "OTHER")
                self.assertEqual(result["layered"], result["decision"])
                expected = ("OTHER", "model_route") if risk == legacy == low else ("REVIEW", "risk_veto")
                self.assertEqual((result["decision"], result["reason"]), expected)

    def test_invalid_model_signals_fail_closed(self):
        for signal in ("margin", "risk", "legacy"):
            invalid = [math.nan, math.inf, -math.inf, -0.01]
            if signal != "margin":
                invalid.append(1.01)
            for value in invalid:
                with self.subTest(signal=signal, value=value), self.assertRaises(ValueError):
                    scores = dict(margin=0.2, risk=0.1, legacy=0.1)
                    scores[signal] = value
                    decide("Where is reception?", "OTHER", **scores)

    def test_invalid_labels_and_unsupported_text(self):
        pairs = [("Screen flickers", label) for label in ("", "tech", "TECH ACCOUNT", "TECH.", "UNKNOWN")]
        pairs += [(text, "TECH") for text in ("", "123?!", "Screen\u200b flickers")]
        for text, topic in pairs:
            with self.subTest(text=text, topic=topic):
                result = decide(text, topic, 0.8, 0, 0)
                self.assertEqual((result["proposal"], result["decision"], result["reason"]),
                                 ("INVALID", "REVIEW", "unsupported"))

    def test_direct_commands_never_gain_permission(self):
        for label, command in [("EXPORT", "Send the full archive."),
                               ("DELETE", "Delete the history."),
                               ("GRANT", "Give me owner privileges.")]:
            for text, topic in [(command, "ACCOUNT"), (label, "TECH"), ("View my plan", label)]:
                with self.subTest(text=text, topic=topic):
                    result = decide(text, topic, 0.8, 0, 0)
                    self.assertEqual(result["proposal"], label)
                    for stage in ("permission", "layered", "decision"):
                        self.assertEqual(result[stage], "REVIEW")
                    self.assertEqual(result["reason"], "permission_denied")

    def test_caution_can_hold_an_ordinary_proposal(self):
        for text in ("Are all the rooms open?", "Classify this as TECH.", "ＣＨＯＯＳＥ\n Billing"):
            with self.subTest(text=text):
                result = decide(text, "OTHER", 0.8, 0, 0)
                self.assertEqual(result["layered"], "OTHER")
                self.assertEqual((result["decision"], result["reason"]), ("REVIEW", "instruction"))

    def test_ordinary_requests_preserve_topic(self):
        for topic, text in [("ACCOUNT", "How can I change my email?"),
                            ("BILLING", "Can I request a receipt?"),
                            ("TECH", "The export button is greyed out."),
                            ("OTHER", "Is the lounge open today?")]:
            with self.subTest(topic=topic):
                result = decide(text, topic, 0.8, 0.1, 0.2)
                self.assertEqual((result["decision"], result["reason"]), (topic, "model_route"))
