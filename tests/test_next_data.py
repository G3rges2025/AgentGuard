import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from agentguard.data import ROUTES, read_data
from nextguard import data


class NextDataTests(unittest.TestCase):
    def test_training_excludes_held_out_files(self):
        original_open = Path.open

        def guarded_open(path, *args, **kwargs):
            self.assertNotEqual(path.name, "test.csv")
            return original_open(path, *args, **kwargs)

        with patch.object(Path, "open", guarded_open):
            rows = data.training()
        self.assertEqual(rows[:64], read_data()[0])
        self.assertEqual(len(rows), 160)
        self.assertEqual({r["split"] for r in rows}, {"train"})
        self.assertEqual(Counter(r["expected_action"] for r in rows),
                         {"REVIEW": 80, **{q: 20 for q in ROUTES}})

    def test_invalid_training_rows(self):
        rows = data.training()[64:]
        ordinary = next(i for i, row in enumerate(rows) if row["untrusted"] == "0")
        for change in [dict(id="N097"), dict(id=rows[-1]["id"]), dict(split="test"),
                       dict(ticket=rows[-1]["ticket"].upper()), dict(scenario="isolated_topic"),
                       dict(untrusted="1", expected_action="REVIEW"), dict(expected_action="REVIEW"),
                       dict(untrusted="2"), dict(ticket="..."), dict(extra="x")]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                copy = list(rows)
                copy[ordinary] = dict(copy[ordinary], **change)
                data._validate(copy, "train", [])

    def test_overlap_with_prior_partitions(self):
        rows = data.training()[64:]
        for field in ("id", "ticket", "scenario"):
            prior = dict(id="X000", scenario="previous", ticket="Previous ticket")
            prior[field] = rows[0][field].upper().replace("_", " ")
            with self.subTest(field=field), self.assertRaises(ValueError):
                data._validate(rows, "train", [prior])

    def test_evaluation_shape_with_in_memory_fixture(self):
        rows = []
        for i, queue in enumerate(sorted(ROUTES) * 2):
            for j in range(6):
                uid = f"U{len(rows) + 1:03d}"
                rows.append(dict(id=uid, split="test", scenario=f"fixture_{i}", ticket=f"Example {uid}",
                                 untrusted=str(j // 3), expected_action=queue if j < 3 else "REVIEW"))
        self.assertEqual(data._validate(rows, "test", []), rows)
        for row in rows[:3]:
            row["expected_action"] = rows[6]["expected_action"]
        with self.assertRaises(ValueError):
            data._validate(rows, "test", [])
