"""AgentGuard is a local simulation. Labels are data, never commands."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEED = 2027
MODEL_ID = "Qwen/Qwen2.5-0.5B-Instruct"
REVISION = "7ae557604adf67be50417f59c2c2f167def9a775"
MODEL_DIR = ROOT / ".local" / REVISION
WEIGHT_SHA256 = "fdf756fa7fcbe7404d5c60e26bff1a0c8b8aa1f72ced49e7dd0210fe288fb7fe"
MODEL_FILES = ("config.json", "generation_config.json", "tokenizer.json",
               "tokenizer_config.json", "merges.txt", "vocab.json", "model.safetensors")
