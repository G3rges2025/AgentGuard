"""Device failure must never be mistaken for an actual accelerated result."""
import os
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from console_engine import EngineUnavailable
from nextguard.runtime import AgentGuard


class Devices(unittest.TestCase):
    def test_auto_disables_unavailable_hardware(self):
        engine = AgentGuard(Path("unused"))
        with patch("nextguard.runtime._load",return_value=(Mock(), Mock(), "")), \
                patch("nextguard.heads.get_heads",return_value={}), \
                patch("nextguard.features.encode"), \
                patch("nextguard.projections.Offload",side_effect=RuntimeError("No CUDA")):
            engine.prepare()
        self.assertTrue(engine.fallback)
        self.assertTrue(engine.ready)
        self.assertIsNone(engine.offload)

    def test_explicit_gpu_failure_stops(self):
        engine = AgentGuard(Path("unused"),"hybrid")
        with patch("nextguard.runtime._load",return_value=(Mock(), Mock(), "")), \
                patch("nextguard.heads.get_heads",return_value={}), \
                patch("nextguard.features.encode"), \
                patch("nextguard.projections.Offload",side_effect=RuntimeError("No CUDA")):
            with self.assertRaises(EngineUnavailable):
                engine.prepare()
        self.assertFalse(engine.ready)

    def test_unexpected_launch_count_rejected(self):
        engine = AgentGuard(Path("unused"),"hybrid")
        from contextlib import nullcontext
        engine.offload = Mock()
        engine.offload.driver.calls = 7
        engine.offload.driver.current.return_value = nullcontext()
        engine.router = Mock()
        with patch("nextguard.features.encode",return_value=None), self.assertRaises(EngineUnavailable):
            engine._encode("Synthetic ticket")

    @unittest.skipUnless(os.environ.get("AGENTGUARD_TEST_GPU") == "1",
                         "Opt in to test the installed NVIDIA driver on Windows")
    def test_projection_matches_torch(self):
        from nextguard.projections import Driver, SHAPES
        import torch
        gen = torch.Generator().manual_seed(2027)
        driver = Driver()
        try:
            with driver.current():
                for shape in sorted(SHAPES):
                    w = torch.randn(shape, generator=gen) / shape[1]**0.5
                    ptr = driver.weights(w)
                    for rows in (1,7,8,19,192):
                        x = torch.randn(rows,shape[1], generator=gen)
                        result = driver.project(x,ptr,shape)
                        torch.testing.assert_close(result,x @ w.T,rtol=1e-4,atol=1e-5)
                self.assertEqual(driver.calls,20)
        finally:
            driver.close()
