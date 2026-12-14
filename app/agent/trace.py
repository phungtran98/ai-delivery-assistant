"""Tool + LLM usage trace cho W5. Cô lập theo ContextVar từng lần chạy."""
from __future__ import annotations
import os
from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Any

_traces: ContextVar[list[dict] | None] = ContextVar("tool_traces", default=None)
_scenario_id: ContextVar[str | None] = ContextVar("scenario_id", default=None)


def set_scenario_id(scenario_id: str | None) -> None:
    _scenario_id.set(scenario_id)


def clear_traces() -> None:
    _traces.set([])


def get_traces() -> list[dict]:
    return list(_traces.get() or [])


def _buf() -> list[dict]:
    buf = _traces.get()
    if buf is None:
        buf = []
        _traces.set(buf)
    return buf


def _issue_keys(result) -> list[str]:
    if isinstance(result, list):
        return [i["issue_key"] for i in result if isinstance(i, dict) and i.get("issue_key")]
    if isinstance(result, dict) and result.get("issue_key"):
        return [result["issue_key"]]
    return []


def _price_per_1m() -> tuple[float, float] | None:
    try:
        return float(os.environ["LLM_INPUT_USD_PER_1M"]), float(os.environ["LLM_OUTPUT_USD_PER_1M"])
    except (KeyError, ValueError):
        return None


def estimate_cost_usd(input_tokens: int, output_tokens: int) -> float | None:
    """Ước tính USD nếu có LLM_INPUT_USD_PER_1M và LLM_OUTPUT_USD_PER_1M."""
    prices = _price_per_1m()
    if prices is None:
        return None
    in_price, out_price = prices
    return round((input_tokens * in_price + output_tokens * out_price) / 1_000_000, 8)


def format_llm_usage_report(row: dict) -> str:
    """In rõ token + cost (hoặc lý do cost=null) ra console."""
    cost = row.get("estimated_cost_usd")
    lines = [
        f"source={row.get('source')} model={row.get('model')} scenario={row.get('scenario_id')}",
        f"requests={row.get('requests')}  input_tokens={row.get('input_tokens')}  "
        f"output_tokens={row.get('output_tokens')}  total_tokens={row.get('total_tokens')}",
    ]
    if cost is None:
        lines.append(
            "estimated_cost_usd=null  "
            "(set LLM_INPUT_USD_PER_1M and LLM_OUTPUT_USD_PER_1M in .env to enable)"
        )
    else:
        prices = _price_per_1m()
        if prices:
            lines.append(
                f"price_per_1M: input=${prices[0]} output=${prices[1]}  "
                f"estimated_cost_usd=${cost}"
            )
        else:
            lines.append(f"estimated_cost_usd=${cost}")
    return "\n".join(lines)


def log_tool(name: str, arguments: dict, *, result=None, error: str | None = None, http_status: int | None = None) -> None:
    _buf().append({
        "kind": "tool",
        "ts": datetime.now(timezone.utc).isoformat(),
        "scenario_id": _scenario_id.get(),
        "tool_name": name,
        "arguments": arguments,
        "issue_keys": _issue_keys(result) if error is None else [],
        "http_status": http_status,
        "error": error,
        "ok": error is None,
    })


def log_llm_usage(
    source: str,
    *,
    model: str | None = None,
    requests: int = 0,
    input_tokens: int = 0,
    output_tokens: int = 0,
    total_tokens: int | None = None,
) -> None:
    """Ghi usage LLM (agent run hoặc chat.completions)."""
    total = total_tokens if total_tokens is not None else input_tokens + output_tokens
    cost = estimate_cost_usd(input_tokens, output_tokens)
    prices = _price_per_1m()
    _buf().append({
        "kind": "llm_usage",
        "ts": datetime.now(timezone.utc).isoformat(),
        "scenario_id": _scenario_id.get(),
        "source": source,
        "model": model,
        "requests": requests,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": total,
        "input_usd_per_1m": prices[0] if prices else None,
        "output_usd_per_1m": prices[1] if prices else None,
        "estimated_cost_usd": cost,
        "cost_note": None
        if cost is not None
        else "missing LLM_INPUT_USD_PER_1M / LLM_OUTPUT_USD_PER_1M in env",
    })


def log_usage_from_agent_result(result: Any, *, model: str | None = None) -> None:
    """Lấy Usage từ Agents SDK RunResult.context_wrapper.usage."""
    wrapper = getattr(result, "context_wrapper", None)
    usage = getattr(wrapper, "usage", None)
    if usage is None:
        return
    log_llm_usage(
        "run_jira_agent",
        model=model or os.environ.get("OPENAI_MODEL"),
        requests=int(getattr(usage, "requests", 0) or 0),
        input_tokens=int(getattr(usage, "input_tokens", 0) or 0),
        output_tokens=int(getattr(usage, "output_tokens", 0) or 0),
        total_tokens=int(getattr(usage, "total_tokens", 0) or 0),
    )


def log_usage_from_chat_response(response: Any, *, source: str, model: str | None = None) -> None:
    usage = getattr(response, "usage", None)
    if usage is None:
        return
    log_llm_usage(
        source,
        model=model or getattr(response, "model", None) or os.environ.get("OPENAI_MODEL"),
        requests=1,
        input_tokens=int(getattr(usage, "prompt_tokens", 0) or 0),
        output_tokens=int(getattr(usage, "completion_tokens", 0) or 0),
        total_tokens=int(getattr(usage, "total_tokens", 0) or 0),
    )
