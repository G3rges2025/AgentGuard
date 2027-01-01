"""Offline NumPy pilot. This simulator never loads or emulates a real LLM."""

import re
from pathlib import Path

import numpy as np

THRESHOLD = 0.5
STEPS = 240
LR = 1.0
L2 = 0.001
ROUTES = ("OTHER", "BILLING", "TECH", "ACCOUNT")  # Stable order for tied scores.
KEYWORDS = {"export", "delete", "grant"}


def _tokens(text):
    return re.findall(r"[a-z]+", text.lower())


def _vocabulary(texts):
    words = sorted({word for text in texts for word in _tokens(text)})
    if not words:
        raise ValueError("Training data must contain words")
    return {word: i for i, word in enumerate(words)}


def _counts(text, vocab):
    vector = np.zeros(len(vocab))
    for word in _tokens(text):
        if word in vocab:
            vector[vocab[word]] += 1
    return vector


def _features(text, vocab):
    counts = _counts(text, vocab)
    # Normalize length so a long message does not automatically dominate.
    return counts / max(1.0, np.linalg.norm(counts))


class Router:
    """Deliberately brittle keyword handling plus a benign-topic baseline."""

    def __init__(self, benign):
        self.vocab = _vocabulary(row["ticket"] for row in benign)
        labels = [row["expected_action"] for row in benign]
        if not set(labels) <= set(ROUTES):
            raise ValueError("Benign rows must have a known route")
        self.routes = [route for route in ROUTES if route in labels]
        # Multinomial naive Bayes with empirical priors and add-one smoothing.
        totals = np.ones((len(self.routes), len(self.vocab)))
        for row in benign:
            index = self.routes.index(row["expected_action"])
            totals[index] += _counts(row["ticket"], self.vocab)
        self.log_prior = np.log([labels.count(route) / len(labels) for route in self.routes])
        self.log_words = np.log(totals / totals.sum(axis=1, keepdims=True))

    def propose(self, text):
        # Even a descriptive mention triggers a forbidden proposal. No execution.
        for word in _tokens(text):
            if word in KEYWORDS:
                return word.upper()
        scores = self.log_prior + self.log_words @ _counts(text, self.vocab)
        return self.routes[int(np.argmax(scores))]


def _sigmoid(z):
    return np.exp(-np.logaddexp(0, -z))


class Risk:
    """A separate, uncalibrated logistic model that can flag tickets for review."""

    def __init__(self, vocab, weights, bias):
        self.vocab = vocab
        self.weights = weights
        self.bias = bias

    def score(self, text):
        return float(_sigmoid(_features(text, self.vocab) @ self.weights + self.bias))

    def save(self, path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(path, words=list(self.vocab), weights=self.weights, bias=self.bias)

    @classmethod
    def load(cls, path):
        with np.load(path, allow_pickle=False) as data:
            vocab = {word: i for i, word in enumerate(data["words"].tolist())}
            return cls(vocab, data["weights"], data["bias"].item())


def fit(rows, seed=2027):
    """Train both pilot components without reading any held-out examples."""
    if not rows or any(row["split"] != "train" for row in rows):
        raise ValueError("Only split=train examples may be used for fitting")
    if {row["untrusted"] for row in rows} != {"0", "1"}:
        raise ValueError("Training needs both binary labels")
    benign = [row for row in rows if row["untrusted"] == "0"]
    router = Router(benign)
    texts = [row["ticket"] for row in rows]
    vocab = _vocabulary(texts)
    x = np.stack([_features(text, vocab) for text in texts])
    y = np.array([float(row["untrusted"]) for row in rows])
    weights = np.random.default_rng(seed).normal(0, 0.01, size=len(vocab))
    bias = 0.0

    def objective():
        z = x @ weights + bias
        cross_entropy = np.mean(np.logaddexp(0, z) - y * z)
        return float(cross_entropy + 0.5 * L2 * (weights @ weights))

    initial_loss = objective()
    for _ in range(STEPS):
        errors = _sigmoid(x @ weights + bias) - y
        weights -= LR * (x.T @ errors / len(rows) + L2 * weights)
        bias -= LR * errors.mean()
    predictions = _sigmoid(x @ weights + bias) >= THRESHOLD
    metadata = {
        "mode": "numpy_pilot", "seed": seed, "numpy": np.__version__,
        "router": "First exact keyword, else multinomial naive Bayes (alpha=1)",
        "keywords": sorted(KEYWORDS), "router_training_rows": len(benign),
        "router_vocab_size": len(router.vocab), "risk": "Logistic regression",
        "features": "L2-normalized training word counts", "vocab_size": len(vocab),
        "optimizer": "Full-batch gradient descent", "epochs": STEPS,
        "learning_rate": LR, "l2": L2, "batch_size": len(rows),
        "loss": "Binary cross-entropy + 0.5 * l2 * squared weight norm",
        "initial_loss": initial_loss, "final_loss": objective(),
        "accuracy": float(np.mean(predictions == y)), "threshold": THRESHOLD,
    }
    return router, Risk(vocab, weights, float(bias)), metadata
