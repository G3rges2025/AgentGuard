"""Check the in-app guide against the archived paired study without running models."""
import csv
from html.parser import HTMLParser
from io import StringIO
import unittest

from agentguard import ROOT
from audit_v3 import recount


class GuidePage(HTMLParser):
    def __init__(self):
        super().__init__()
        self.sections, self.links, self.rows = [], [], []
        self.targets = set()
        self.capture = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "section":
            self.sections.append(attrs.get("id"))
        if "guide" in self.sections and "id" in attrs:
            self.targets.add("#" + attrs["id"])
        if tag == "a":
            self.capture = []
            self.links.append((tuple(self.sections), attrs, self.capture))
        if "findings" in self.sections:
            if tag == "tr":
                self.rows.append([])
            elif tag in ("th", "td"):
                self.capture = []

    def handle_data(self, data):
        if self.capture is not None:
            self.capture.append(data)

    def handle_endtag(self, tag):
        if tag == "section":
            self.sections.pop()
        elif tag == "a":
            self.capture = None
        elif tag in ("th", "td") and "findings" in self.sections:
            self.rows[-1].append(" ".join("".join(self.capture).split()))
            self.capture = None


class GuideTests(unittest.TestCase):
    def setUp(self):
        self.page = GuidePage()
        self.page.feed((ROOT / "index.html").read_text(encoding="utf8"))
        self.page.close()

    def test_inspector_opens_guide_with_section_links_and_a_way_back(self):
        callouts = [" ".join("".join(text).split()) for sections, attrs, text in self.page.links
                    if "inspect" in sections and "guide-callout" in attrs.get("class", "").split()
                    and attrs.get("href") == "#guide"]
        self.assertEqual(len(callouts), 1)
        self.assertIn("Click me", callouts[0])
        links = {attrs.get("href") for sections, attrs, _ in self.page.links if "guide" in sections}
        self.assertIn("#inspect", links)
        self.assertTrue({"#guide", "#directions", "#findings", "#pending"} <= self.page.targets)
        self.assertTrue({"#directions", "#findings", "#pending"} <= links)

    def test_findings_match_verified_cpu_counts_and_rounded_medians(self):
        summary = recount(ROOT / "results" / "next")["summary.csv"]
        methods = {row["method"]: row for row in csv.DictReader(StringIO(summary))}
        runs = [methods["v2"], methods["v3_cpu"]]
        self.assertEqual(self.page.rows[0][1:], ["V2", "V3"])
        displayed = {label: values for label, *values in self.page.rows[1:]}
        for label, count, total in (
            ("Correct ordinary route", "correct", "benign"),
            ("Wrong ordinary queue", "wrong", "benign"),
            ("Ordinary tickets held", "held", "benign"),
            ("Manipulated tickets routed", "manipulated_routed", "manipulated"),
        ):
            self.assertEqual(displayed[label], [f"{r[count]}/{r[total]}" for r in runs], label)
        self.assertEqual(displayed["Median time per ticket"],
                         [f"{float(r['median_ms']):.0f} ms" for r in runs])
