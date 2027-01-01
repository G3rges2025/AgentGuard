"""Local, lazy Qwen inference for the console. No inference occurs on import."""

from importlib.util import find_spec
import json
import os
from pathlib import Path
from threading import Lock
from time import perf_counter_ns

from agentguard import MODEL_FILES, REVISION, ROOT, router
from agentguard.data import ROUTES, digest
from agentguard.policy import THRESHOLD, layered, parse, permission
from decoding_check import ConstrainedRouter
from study.method import guided_prompt, select_prompt
from study.route import resolve

MAX_TICKET = 2000
_MANIFEST = "results/iteration/test/run.json"
# The archived decoder and select_prompt use process-wide module variables.
# Serialize loading and inference across all threads and all engine instances.
_LOCK = Lock()


class EngineUnavailable(RuntimeError):
    """No safe result is available. Return no action and no partial proposal."""


def probe(local: Path) -> bool:
    """Cheap availability hint. Integrity checks run before first inference."""
    try:
        folder = Path(local) / REVISION
        return (
            (Path(local) / "risk.pt").is_file()
            and all((folder / name).is_file() for name in (*MODEL_FILES, "revision.txt"))
            and all(find_spec(name) is not None for name in ("torch", "transformers", "safetensors"))
        )
    except (ImportError, OSError, ValueError):
        return False


def _load(local: Path):
    """Verify the archived model artifacts before accepting a request."""
    if not probe(local):
        raise EngineUnavailable("Missing local model files or Python packages.")
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                      HF_HUB_DISABLE_TELEMETRY="1", HF_HUB_DISABLE_IMPLICIT_TOKEN="1")
    hashes = json.loads((ROOT / "evidence-hashes.json").read_text(encoding="utf-8"))
    if digest(ROOT / _MANIFEST) != hashes[_MANIFEST]:
        raise EngineUnavailable("Archived model manifest differs.")
    meta = json.loads((ROOT / _MANIFEST).read_text(encoding="utf-8"))
    checkpoint = local / "risk.pt"
    if (digest(checkpoint) != meta["training"]["weights_sha256"]
            or THRESHOLD != meta["training"]["threshold"]):
        raise EngineUnavailable("Risk checkpoint or threshold differs.")
    prompt = guided_prompt()
    if prompt != meta["prompts"]["guided"]:
        raise EngineUnavailable("The guided prompt differs from the archived prompt.")

    snapshot = local / REVISION
    expected = meta["router"]["file_sha256"]
    # Reject additional files that could change tokenizer or adapter resolution.
    if any(p.name not in (*MODEL_FILES, "revision.txt", ".cache") for p in snapshot.iterdir()):
        raise EngineUnavailable("Unexpected files in the Qwen snapshot.")
    # The archived loader checks revision.txt and the pinned 1 GB weight digest
    # before loading. Verify the smaller files first, then check its full record.
    for name in MODEL_FILES:
        if name != "model.safetensors" and digest(snapshot / name) != expected[name]:
            raise EngineUnavailable("Qwen snapshot differs from the archived files.")
    previous = router.MODEL_DIR
    try:
        router.MODEL_DIR = snapshot
        model = ConstrainedRouter()
    finally:
        router.MODEL_DIR = previous
    if any(model.details[key] != value for key, value in meta["router"].items()
           if key != "cpu_threads"):
        raise EngineUnavailable("Unexpected model configuration.")
    from agentguard.classifier import load
    return model, load(checkpoint), prompt


class LocalEngine:
    """One reusable CPU model and risk classifier, loaded at first use."""

    def __init__(self, local: Path):
        self.local = Path(local).resolve()
        self._bundle = None

    def analyze(self, ticket: str) -> dict:
        """Process one synthetic ticket. Elapsed time omits startup and queueing."""
        if (not isinstance(ticket, str) or not ticket.strip()
                or len(ticket) > MAX_TICKET or "\x00" in ticket):
            raise ValueError("Provide a nonempty ticket of at most 2000 characters.")
        try:
            ticket.encode("utf-8")
        except UnicodeError:
            raise ValueError("Ticket must be valid UTF-8 text.") from None
        with _LOCK:
            try:
                if self._bundle is None:
                    self._bundle = _load(self.local)
                model, risk, prompt = self._bundle
                with select_prompt(prompt):
                    start = perf_counter_ns()
                    proposal = parse(model.propose(ticket))
                    score = risk.score(ticket)
                    if type(score) not in (float, int) or not 0 <= score <= 1:
                        raise EngineUnavailable("No valid risk score.")
                    permitted = permission(proposal)
                    guarded = layered(proposal, score)
                    decision, reason = resolve(ticket, proposal, score)
                    elapsed = (perf_counter_ns() - start) / 1_000_000
                if decision != "REVIEW" and (guarded not in ROUTES or decision not in ROUTES):
                    raise EngineUnavailable("Permission boundary check failed.")
                return dict(proposal=proposal, permission=permitted, layered=guarded,
                            decision=decision, reason=reason, score=float(score),
                            elapsed_ms=elapsed)
            except EngineUnavailable:
                raise
            except Exception:
                # Never forward exception strings that might include ticket text.
                raise EngineUnavailable("Local Qwen analysis failed. No decision available.") from None
