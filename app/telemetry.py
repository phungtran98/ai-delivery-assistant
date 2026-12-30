"""Structured request and model metadata shared by the delivery flows."""
import json
import logging
import math
import os
from contextvars import ContextVar

request_id: ContextVar[str | None] = ContextVar("request_id", default=None)
_logger = logging.getLogger("delivery.telemetry")


def record(event: str, **metadata) -> None:
    _logger.info("%s", json.dumps({"event": event, "request_id": request_id.get(), **metadata}))


def configured_price(name: str) -> float | None:
    try:
        value = float(os.environ[name])
    except (KeyError, ValueError):
        return None
    return value if math.isfinite(value) and value >= 0 else None


def model_usage(response, *, operation: str, model: str, embedding: bool = False) -> None:
    usage = getattr(response, "usage", None)
    if usage is None:
        return
    input_tokens = usage.prompt_tokens if not embedding else usage.total_tokens
    output_tokens = usage.completion_tokens if not embedding else 0
    input_var = "EMBEDDING_USD_PER_1M" if embedding else "LLM_INPUT_USD_PER_1M"
    output_var = "LLM_OUTPUT_USD_PER_1M"
    input_price = configured_price(input_var)
    output_price = 0.0 if embedding else configured_price(output_var)
    cost = None
    if input_price is not None and output_price is not None:
        cost = round((input_tokens * input_price + output_tokens * output_price) / 1_000_000, 8)
    record("model_usage", operation=operation, model=model, input_tokens=input_tokens,
           output_tokens=output_tokens, total_tokens=usage.total_tokens, estimated_cost_usd=cost)
