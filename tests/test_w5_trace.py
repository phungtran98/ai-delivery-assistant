"""W5 trace: cô lập theo ContextVar + llm_usage."""
from contextvars import copy_context

from app.agent.trace import (
    clear_traces,
    estimate_cost_usd,
    format_llm_usage_report,
    get_traces,
    log_llm_usage,
    log_tool,
    set_scenario_id,
)


def test_clear_and_log_roundtrip():
    clear_traces()
    set_scenario_id("AGENT-01")
    log_tool("get_project_info", {"project_key": "ALPHA"}, result={"project_key": "ALPHA"}, http_status=200)
    traces = get_traces()
    assert len(traces) == 1
    assert traces[0]["kind"] == "tool"
    assert traces[0]["tool_name"] == "get_project_info"
    assert traces[0]["scenario_id"] == "AGENT-01"
    assert traces[0]["ok"] is True


def test_log_llm_usage_and_cost(monkeypatch):
    clear_traces()
    set_scenario_id("AGENT-02")
    monkeypatch.setenv("LLM_INPUT_USD_PER_1M", "1")
    monkeypatch.setenv("LLM_OUTPUT_USD_PER_1M", "2")
    log_llm_usage(
        "run_jira_agent",
        model="test-model",
        requests=2,
        input_tokens=1_000_000,
        output_tokens=500_000,
    )
    row = get_traces()[0]
    assert row["kind"] == "llm_usage"
    assert row["scenario_id"] == "AGENT-02"
    assert row["total_tokens"] == 1_500_000
    assert row["estimated_cost_usd"] == 2.0
    assert row["cost_note"] is None
    assert estimate_cost_usd(0, 0) == 0.0
    report = format_llm_usage_report(row)
    assert "estimated_cost_usd=$2.0" in report


def test_cost_null_note_when_prices_missing(monkeypatch):
    clear_traces()
    monkeypatch.delenv("LLM_INPUT_USD_PER_1M", raising=False)
    monkeypatch.delenv("LLM_OUTPUT_USD_PER_1M", raising=False)
    log_llm_usage("run_jira_agent", model="m", requests=1, input_tokens=10, output_tokens=5)
    row = get_traces()[0]
    assert row["estimated_cost_usd"] is None
    assert "LLM_INPUT_USD_PER_1M" in (row["cost_note"] or "")
    assert "cost_usd=null" in format_llm_usage_report(row) or "estimated_cost_usd=null" in format_llm_usage_report(row)


def test_traces_isolated_across_copied_contexts():
    clear_traces()
    log_tool("outer", {"k": 1}, http_status=200, error=None, result={"issue_key": "ALPHA-1"})

    def inner():
        clear_traces()
        log_tool("inner", {"k": 2}, http_status=403, error="denied")
        assert [t["tool_name"] for t in get_traces()] == ["inner"]

    copy_context().run(inner)
    assert [t["tool_name"] for t in get_traces()] == ["outer"]
