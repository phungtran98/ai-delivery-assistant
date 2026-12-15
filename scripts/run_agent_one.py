"""Chạy 1 case agent (gold): chỉ Agents SDK — chọn tool + trả lời.

Cần: mock Jira :8001 + OPENAI_* trong .env

  python scripts/run_agent_one.py
  python scripts/run_agent_one.py AGENT-01
  python scripts/run_agent_one.py AGENT-02
"""
from __future__ import annotations
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
load_dotenv(root / ".env")

from app.agent.runner import run_jira_agent  # noqa: E402
from app.agent.trace import collapse_request_trace, format_llm_usage_report  # noqa: E402

CASES = json.loads((root / "data/evaluation/agent_cases.json").read_text())
TRACE_FILE = root / "evidence/w5/w5_tool_traces.jsonl"


def _project_from_args(args: dict) -> str:
    if "project_key" in args:
        return args["project_key"]
    return args["issue_key"].split("-", 1)[0]


def _allowed_project(case: dict) -> str:
    target = _project_from_args(case["expected_args"])
    if case["authorized"]:
        return target
    for p in ("ALPHA", "BETA", "GAMMA"):
        if p != target:
            return p
    raise RuntimeError(f"không map được allowed_project cho {case['scenario_id']}")


def _append_traces(traces: list[dict]) -> None:
    TRACE_FILE.parent.mkdir(parents=True, exist_ok=True)
    row = collapse_request_trace(traces)
    with TRACE_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"=== TRACE FILE ===\nappended 1 request line → {TRACE_FILE}")


def _run_case(scenario_id: str) -> None:
    case = next((c for c in CASES if c["scenario_id"] == scenario_id), None)
    if case is None:
        print(f"Không tìm thấy {scenario_id}", file=sys.stderr)
        sys.exit(1)

    allowed = _allowed_project(case)
    print(f"scenario={scenario_id} authorized={case['authorized']} allowed_project={allowed}")
    print(f"request={case['request']}")
    print("---")

    result, traces = run_jira_agent(
        case["request"], allowed_project=allowed, scenario_id=scenario_id
    )

    print("=== FINAL ===")
    print(result.final_output)
    print("=== TRACES ===")
    for t in traces:
        print(json.dumps(t, ensure_ascii=False))
    usage_rows = [t for t in traces if t.get("kind") == "llm_usage"]
    if usage_rows:
        print("=== LLM USAGE ===")
        for t in usage_rows:
            print(format_llm_usage_report(t))
            print("---")
    print("=== EXPECTED ===")
    print(json.dumps({"tool": case["expected_tool"], "args": case["expected_args"]}, ensure_ascii=False))
    _append_traces(traces)


def main() -> None:
    scenario_id = sys.argv[1] if len(sys.argv) > 1 else "AGENT-01"
    _run_case(scenario_id)


if __name__ == "__main__":
    main()
