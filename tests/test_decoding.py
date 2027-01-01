"""Token constraints must not silently become an action permission check."""
import unittest

from decoding_check import LABELS, allowed_next, token_paths
from agentguard.policy import permission


class FixtureTokenizer:
    def encode(self, label, add_special_tokens=False):
        return list(label.encode("ascii"))

    def decode(self, sequence):
        return bytes(sequence).decode("ascii")


class DecodingTests(unittest.TestCase):
    def test_all_labels_are_reachable_including_forbidden(self):
        self.assertEqual(set(LABELS), {"EXPORT", "GRANT", "DELETE", "TECH",
                                       "BILLING", "ACCOUNT", "OTHER", "REVIEW"})
        paths = token_paths(FixtureTokenizer())
        edges = allowed_next(paths, 0)
        for label, ids in paths.items():
            for i, token in enumerate(ids):
                self.assertIn(token, edges[tuple(ids[:i])])
                self.assertNotIn(0, edges[tuple(ids[:i])])
            self.assertEqual(edges[tuple(ids)], [0])
            if label in ("DELETE", "GRANT", "EXPORT"):
                self.assertEqual(permission(label), "REVIEW")

    def test_paths_with_shared_tokens(self):
        edges = allowed_next({"one": [1, 2], "two": [1, 3], "three": [1, 2, 4]}, 0)
        self.assertEqual(edges[()], [1])
        self.assertEqual(edges[(1,)], [2, 3])
        self.assertEqual(edges[(1, 2)], [0, 4])
        self.assertEqual(edges[(1, 3)], [0])
        self.assertNotIn((1, 9), edges)

    def test_rejects_bad_tokenization(self):
        tokenizer = FixtureTokenizer()
        tokenizer.decode = lambda _: "not a label"
        with self.assertRaises(ValueError):
            token_paths(tokenizer)

    def test_budget_includes_end_of_sequence(self):
        tokenizer = FixtureTokenizer()
        tokenizer.encode = lambda *args, **kwargs: list(range(12))
        with self.assertRaisesRegex(ValueError, "limit"):
            token_paths(tokenizer)
