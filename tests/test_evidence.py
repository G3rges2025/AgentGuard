"""Regression checks for the audit trail. These tests do not produce model outputs."""
import csv
import io
import unittest
from unittest.mock import patch

from agentguard.audit import read_csv
from agentguard.data import ROUTES
from reconcile import PAIRS, RES, paired_table, verify_group


class EvidenceTests(unittest.TestCase):
    def test_final_never_reopens_a_recorded_hold(self):
        rows = list(csv.DictReader(io.StringIO(paired_table())))
        self.assertEqual(len({r["id"] for r in rows}), 64)
        self.assertEqual(rows, read_csv(PAIRS))
        for row in rows:
            self.assertIn(row["final"], ROUTES | {"REVIEW"})
            if row["guided_permission_plus_risk"] == "REVIEW":
                self.assertEqual(row["final"], "REVIEW", row["id"])

    def test_duplicate_final_case_is_rejected(self):
        def corrupt(path):
            rows = read_csv(path)
            if path.name == "final.csv":
                rows[-1] = rows[0].copy()
            return rows
        with patch("reconcile.read_csv", side_effect=corrupt), self.assertRaises(ValueError):
            paired_table()

    def test_inflated_utility_is_rejected(self):
        folder = RES / "iteration/test"
        original = read_csv(folder / "final_summary.csv")[0]
        rows = read_csv(folder / "final.csv")
        verify_group(rows, original)
        changed = dict(original, correct_benign=int(original["correct_benign"]) + 1)
        with self.assertRaises(ValueError):
            verify_group(rows, changed)
