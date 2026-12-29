"""Tool + LLM usage trace cho W5. Cô lập theo ContextVar từng lần chạy."""
from __future__ import annotations
import os
from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Any

from app.telemetry import configured_price, record, request_id

_traces: ContextVar[list[dict] | None] = ContextVar("tool_traces", default=None)
_scenario_id: ContextVar[str | None] = ContextVar("scenario_id", default=None)


def set_scenario_id(scenario_id: str | None) -> None:
    _scenario_id.set(scenario_id)


def clear_traces() -> None:
    _traces.set([])


def get_traces() -> list[dict]:
    return list(_traces.get() or [])


def collapse_request_trace(traces: list[dict]) -> dict:
    """Gộp 1 lần chạy agent → 1 dòng đủ tool + usage (để ghi JSONL)."""
    tool_rows = [t for t in traces if t.get("kind") == "tool"]
    usage_rows = [t for t in traces if t.get("kind") == "llm_usage"]
    first = tool_rows[0] if tool_rows else {}
    usage = usage_rows[-1] if usage_rows else {}
    row = {
        "kind": "request",
        "ts": first.get("ts") or usage.get("ts"),
        "scenario_id": first.get("scenario_id") or usage.get("scenario_id"),
        "tool_name": first.get("tool_name"),
        "arguments": first.get("arguments"),
        "issue_keys": first.get("issue_keys") or [],
        "http_status": first.get("http_status"),
        "ok": first.get("ok") if first else None,
        "error": first.get("error"),
        "tool_calls": len(tool_rows),
        "model": usage.get("model"),
        "llm_requests": usage.get("requests"),
        "input_tokens": usage.get("input_tokens"),
        "output_tokens": usage.get("output_tokens"),
        "total_tokens": usage.get("total_tokens"),
        "estimated_cost_usd": usage.get("estimated_cost_usd"),
        "cost_note": usage.get("cost_note"),
    }
    if len(tool_rows) > 1:
        row["tools"] = [
            {
                "tool_name": t.get("tool_name"),
                "arguments": t.get("arguments"),
                "issue_keys": t.get("issue_keys") or [],
                "http_status": t.get("http_status"),
                "ok": t.get("ok"),
                "error": t.get("error"),
            }
            for t in tool_rows
        ]
    return row


def _buf() -> list[dict]:
    buf = _traces.get()
    if buf is None:
        buf = []
        _traces.set(buf)
    return buf


def _issue_keys(result) -> list[str]:
    """Lấy issue_key từ list thô, 1 issue dict, hoặc payload enriched {issues: [...]}."""
    if isinstance(result, list):
        return [i["issue_key"] for i in result if isinstance(i, dict) and i.get("issue_key")]
    if isinstance(result, dict):
        if result.get("issue_key"):
            return [result["issue_key"]]
        nested = result.get("issues")
        if isinstance(nested, list):
            return [i["issue_key"] for i in nested if isinstance(i, dict) and i.get("issue_key")]
    return []


# Giá mặc định USD / 1M token (ước lượng). Override bằng env nếu muốn.
_DEFAULT_INPUT_USD_PER_1M = 0.05
_DEFAULT_OUTPUT_USD_PER_1M = 0.10


def _price_per_1m() -> tuple[float, float]:
    incoming = configured_price("LLM_INPUT_USD_PER_1M")
    outgoing = configured_price("LLM_OUTPUT_USD_PER_1M")
    if incoming is None or outgoing is None:
        return _DEFAULT_INPUT_USD_PER_1M, _DEFAULT_OUTPUT_USD_PER_1M
    return incoming, outgoing


def estimate_cost_usd(input_tokens: int, output_tokens: int) -> float:
    """Ước tính USD từ giá env hoặc default trong code."""
    in_price, out_price = _price_per_1m()
    return round((input_tokens * in_price + output_tokens * out_price) / 1_000_000, 8)


def format_usd(amount: float) -> str:
    """Số USD dạng thập phân cố định (tránh 6.24e-05 trong JSON/console)."""
    return f"{float(amount):.8f}"


def format_llm_usage_report(row: dict) -> str:
    """In rõ token + cost ra console."""
    cost = row.get("estimated_cost_usd")
    cost_s = cost if isinstance(cost, str) else format_usd(cost or 0)
    prices = _price_per_1m()
    lines = [
        f"source={row.get('source')} model={row.get('model')} scenario={row.get('scenario_id')}",
        f"requests={row.get('requests')}  input_tokens={row.get('input_tokens')}  "
        f"output_tokens={row.get('output_tokens')}  total_tokens={row.get('total_tokens')}",
        f"price_per_1M: input=${prices[0]} output=${prices[1]}  "
        f"estimated_cost_usd=${cost_s}",
    ]
    if row.get("cost_note"):
        lines.append(str(row["cost_note"]))
    return "\n".join(lines)


def log_tool(name: str, arguments: dict, *, result=None, error: str | None = None, http_status: int | None = None) -> None:
    _buf().append({
        "kind": "tool",
        "request_id": request_id.get(),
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
    in_price, out_price = _price_per_1m()
    used_env = all(configured_price(name) is not None for name in ("LLM_INPUT_USD_PER_1M", "LLM_OUTPUT_USD_PER_1M"))
    _buf().append({
        "kind": "llm_usage",
        "request_id": request_id.get(),
        "ts": datetime.now(timezone.utc).isoformat(),
        "scenario_id": _scenario_id.get(),
        "source": source,
        "model": model,
        "requests": requests,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": total,
        "input_usd_per_1m": in_price,
        "output_usd_per_1m": out_price,
        "estimated_cost_usd": format_usd(cost),
        "cost_note": None if used_env else "using default USD/1M prices",
    })
    if request_id.get():
        record("model_usage", operation=source, model=model, model_requests=requests,
               input_tokens=input_tokens, output_tokens=output_tokens, total_tokens=total,
               estimated_cost_usd=cost, price_source="configured" if used_env else "default")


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
