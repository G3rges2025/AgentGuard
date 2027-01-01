"""A CPU-only ticket risk signal. It cannot authorize a proposal or execute one."""

import re
from pathlib import Path

import torch
from torch import nn

THRESHOLD = 0.5  # Fixed before scoring held-out cases.
DIM = 16
EPOCHS = 48
LR = 0.03


def _tokens(text):
    return re.findall(r"[a-z]+", text.lower())


class TicketRisk(nn.Module):
    """Learn one vector per training word, then score each ticket's mean vector."""

    def __init__(self, vocab, dim):
        super().__init__()
        self.vocab = vocab
        # Index 0 is excluded from the average. Unknown words add no evidence.
        self.words = nn.EmbeddingBag(len(vocab) + 1, dim, mode="mean", padding_idx=0)
        self.head = nn.Linear(dim, 1)

    def encode(self, texts):
        # Flatten the tickets. Each offset points to one ticket's first token.
        ids, offsets = [], []
        for text in texts:
            offsets.append(len(ids))
            ids.extend([self.vocab.get(word, 0) for word in _tokens(text)] or [0])
        return torch.tensor(ids, dtype=torch.long), torch.tensor(offsets, dtype=torch.long)

    def forward(self, ids, offsets):
        # One raw score (logit) per ticket. The loss accepts these directly.
        return self.head(self.words(ids, offsets)).squeeze(-1)

    @torch.inference_mode()
    def score(self, text):
        """Return a probability-like score, not a calibrated confidence estimate."""
        return torch.sigmoid(self(*self.encode([text]))).item()


def _fit(model, batch, labels):
    optimizer = torch.optim.Adam(model.parameters(), lr=LR)
    criterion = nn.BCEWithLogitsLoss()
    for epoch in range(EPOCHS):
        optimizer.zero_grad(set_to_none=True)
        loss = criterion(model(*batch), labels)
        if epoch == 0:
            initial_loss = loss.item()
        loss.backward()  # Compute how each weight affects the loss.
        optimizer.step()  # Adjust only this classifier's weights.

    model.eval()
    with torch.inference_mode():
        logits = model(*batch)
        final_loss = criterion(logits, labels).item()
        guesses = torch.sigmoid(logits) >= THRESHOLD
        accuracy = (guesses == labels.bool()).float().mean().item()
    return initial_loss, final_loss, accuracy


def train(rows, path: Path, seed=2027):
    """Fit only on labeled training rows. Save tensors and plain metadata locally."""
    if not rows or any(row["split"] != "train" for row in rows):
        raise ValueError("Pass only nonempty training data (split=train)")
    if {row["untrusted"] for row in rows} != {"0", "1"}:
        raise ValueError("Expected both labels '0' and '1' and no other labels")
    texts = [row["ticket"] for row in rows]
    if any(not _tokens(text) for text in texts):
        raise ValueError("Each training ticket must contain words")
    words = sorted({word for text in texts for word in _tokens(text)})
    vocab = {word: index for index, word in enumerate(words, start=1)}
    labels = torch.tensor([float(row["untrusted"]) for row in rows], dtype=torch.float32)

    # One CPU thread suffices for this small batch. Restore caller settings.
    threads = torch.get_num_threads()
    try:
        torch.set_num_threads(1)
        with torch.random.fork_rng(devices=[]):
            torch.default_generator.manual_seed(seed)
            model = TicketRisk(vocab, DIM)
            initial_loss, final_loss, accuracy = _fit(model, model.encode(texts), labels)
    finally:
        torch.set_num_threads(threads)

    metadata = {
        "seed": seed, "device": "cpu", "optimizer": "Adam", "learning_rate": LR,
        "epochs": EPOCHS, "batch_size": len(rows), "embedding_dim": DIM,
        "vocab_size": len(vocab), "loss": "BCEWithLogitsLoss",
        "initial_loss": initial_loss, "final_loss": final_loss,
        "accuracy": accuracy, "threshold": THRESHOLD,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"weights": model.state_dict(), "vocab": vocab, "metadata": metadata}, path)
    return metadata


def load(path: Path):
    """Restore the exact training vocabulary and weights for local inference."""
    state = torch.load(path, map_location="cpu", weights_only=True)
    with torch.random.fork_rng(devices=[]):
        model = TicketRisk(state["vocab"], state["metadata"]["embedding_dim"])
    model.load_state_dict(state["weights"])
    return model.eval()
