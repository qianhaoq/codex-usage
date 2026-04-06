"""Token pricing for OpenAI models used by Codex CLI.

Prices are in USD per 1M tokens (input/output).
Source: https://platform.openai.com/docs/pricing (as of 2026-04)
"""

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class ModelPrice:
    input_per_1m: float   # USD
    output_per_1m: float  # USD
    cached_per_1m: float  # USD (cached input)


# Model pricing table. Keys are matched by prefix (longest match wins).
# Codex CLI uses tokens_used as a combined total; we use a blended rate.
_PRICES: dict[str, ModelPrice] = {
    "gpt-5.4":        ModelPrice(input_per_1m=5.00,  output_per_1m=20.00, cached_per_1m=2.50),
    "gpt-5":          ModelPrice(input_per_1m=5.00,  output_per_1m=20.00, cached_per_1m=2.50),
    "o4-mini":        ModelPrice(input_per_1m=1.10,  output_per_1m=4.40,  cached_per_1m=0.275),
    "o4":             ModelPrice(input_per_1m=10.00, output_per_1m=40.00, cached_per_1m=2.50),
    "o3-mini":        ModelPrice(input_per_1m=1.10,  output_per_1m=4.40,  cached_per_1m=0.55),
    "o3":             ModelPrice(input_per_1m=10.00, output_per_1m=40.00, cached_per_1m=2.50),
    "gpt-4.1-mini":   ModelPrice(input_per_1m=0.40,  output_per_1m=1.60,  cached_per_1m=0.10),
    "gpt-4.1-nano":   ModelPrice(input_per_1m=0.10,  output_per_1m=0.40,  cached_per_1m=0.025),
    "gpt-4.1":        ModelPrice(input_per_1m=2.00,  output_per_1m=8.00,  cached_per_1m=0.50),
    "gpt-4o-mini":    ModelPrice(input_per_1m=0.15,  output_per_1m=0.60,  cached_per_1m=0.075),
    "gpt-4o":         ModelPrice(input_per_1m=2.50,  output_per_1m=10.00, cached_per_1m=1.25),
    "gpt-4":          ModelPrice(input_per_1m=30.00, output_per_1m=60.00, cached_per_1m=15.00),
}

# Blended rate assumption: 70% input / 30% output (typical for coding agents)
_INPUT_RATIO = 0.70
_OUTPUT_RATIO = 0.30


def get_price(model: Optional[str]) -> Optional[ModelPrice]:
    if not model:
        return None
    model_lower = model.lower()
    # Longest prefix match
    best_key = max(
        (k for k in _PRICES if model_lower.startswith(k)),
        key=len,
        default=None,
    )
    return _PRICES.get(best_key) if best_key else None


def estimate_cost_usd(tokens: int, model: Optional[str]) -> Optional[float]:
    """Estimate cost in USD using a blended input/output ratio."""
    price = get_price(model)
    if price is None:
        return None
    blended = price.input_per_1m * _INPUT_RATIO + price.output_per_1m * _OUTPUT_RATIO
    return tokens / 1_000_000 * blended
