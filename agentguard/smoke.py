"""One harmless, local test with no training or tool use."""
import argparse
from .router import QwenRouter, WARMUP
from .policy import parse

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--device", choices=["auto", "cpu", "cuda", "mps"], default="auto")
    router = QwenRouter(p.parse_args().device)
    value = router.propose(WARMUP)
    print("Warm-up ticket:", WARMUP)
    print("Response:", repr(value), "Parsed label:", parse(value))
