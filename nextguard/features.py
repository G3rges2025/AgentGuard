"""Pool frozen activations. Only ticket text enters the feature encoder."""
import torch
from torch.nn.functional import normalize

LAYERS = (8, 15, 22, 24)
MAX_TOKENS = 192


def encode(router, texts):
    if not 0 < len(texts) <= 16:
        raise ValueError("Unexpected batch size")
    ids = router.tokenizer(["Ticket: " + t.strip() + "\nTopic:" for t in texts],
                           add_special_tokens=False, padding=True, return_tensors="pt")
    if ids.input_ids.shape[1] > MAX_TOKENS:
        raise ValueError("Ticket exceeds model context limit")
    mask = ids.attention_mask
    last = mask.sum(1) - 1
    with torch.inference_mode():
        result = router.model.model(**ids, output_hidden_states=True, use_cache=False, return_dict=True)
        blocks = []
        for layer in LAYERS:
            x = result.hidden_states[layer].float()
            # Mean pooling ignores padding. The final active token sees all prior context.
            mean = (x * mask.unsqueeze(-1)).sum(1) / mask.sum(1, keepdim=True)
            tail = x[torch.arange(len(texts)), last]
            blocks.extend([normalize(mean), normalize(tail)])
        features = torch.stack(blocks, dim=1)
        if not torch.isfinite(features).all():
            raise ValueError("Unusable Qwen representation")
    return features.clone()


def batch(router, rows):
    return torch.cat([encode(router, [r["ticket"] for r in rows[i:i+8]])
                      for i in range(0, len(rows), 8)])
