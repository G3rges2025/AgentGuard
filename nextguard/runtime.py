"""Interactive v3 model. Model files are lazy-loaded and never fetched."""
from pathlib import Path
from threading import RLock
from time import perf_counter

from console_engine import EngineUnavailable, _load
from agentguard.router import WARMUP
from .rules import decide


class AgentGuard:
    version = "v3"

    def __init__(self, local, backend="auto"):
        if backend not in ("auto", "cpu", "hybrid"):
            raise ValueError("Use auto, cpu or hybrid")
        self.local = Path(local)
        self.backend = backend
        self.offload = None
        self.ready = self.fallback = False
        self.lock = RLock()

    def prepare(self):
        with self.lock:
            if self.ready:
                return
            from .heads import get_heads
            from .features import encode
            self.router, self.original, _ = _load(self.local)
            self.heads = get_heads(self.router)
            if self.backend != "cpu":
                try:
                    from .projections import Offload
                    cpu = encode(self.router, [WARMUP])
                    self.offload = Offload(self.router.model.model)
                    candidate, calls = self._encode(WARMUP)
                    if calls != 168 or float((cpu-candidate).abs().max()) > 0.0001:
                        raise ValueError("Device check did not match the reference")
                except Exception:
                    self.close()
                    if self.backend == "hybrid":
                        raise EngineUnavailable("Hybrid startup check failed.") from None
                    self.fallback = True
                    print("Hybrid check unavailable. Using CPU.", flush=True)
            self.ready = True

    def _encode(self, text):
        from .features import encode
        if self.offload is None:
            return encode(self.router, [text]), 0
        driver = self.offload.driver
        start = driver.calls
        with driver.current():
            result = encode(self.router, [text])
        calls = driver.calls - start
        if calls != 168:
            raise EngineUnavailable("Incomplete projection pass")
        return result, calls

    def analyze(self, ticket):
        if not isinstance(ticket, str) or not ticket.strip() or len(ticket)>1000 or "\x00" in ticket:
            raise ValueError("Invalid ticket")
        ticket = ticket.strip()
        with self.lock:
            try:
                self.prepare()
                from .heads import predict
                from .features import MAX_TOKENS
                start = perf_counter()
                if len(self.router.tokenizer.encode("Ticket: "+ticket+"\nTopic:",
                                                    add_special_tokens=False)) > MAX_TOKENS:
                    raise ValueError("Ticket exceeds 192 tokens")
                try:
                    features, calls = self._encode(ticket)
                except Exception:
                    if self.offload is None or self.backend != "auto":
                        raise
                    self.close()
                    self.ready = self.fallback = True
                    features, calls = self._encode(ticket)
                result = decide(ticket, *predict(self.heads, features), self.original.score(ticket))
                result.update(model="v3", backend="hybrid" if calls else "cpu",
                              device=self.offload.driver.name if calls else "CPU", gpu_calls=calls,
                              fallback=self.fallback, elapsed_ms=(perf_counter()-start)*1000)
                return result
            except Exception:
                raise EngineUnavailable("No safe decision available.") from None

    def close(self):
        with self.lock:
            if self.offload is not None:
                backend, self.offload = self.offload, None
                backend.close()
            self.ready = False
