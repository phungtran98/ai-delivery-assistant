"""Chạy 1 case agent (gold). Nếu có get_sprint_issues ok → in evidence + summary.

Cần: mock Jira :8001 + OPENAI_* trong .env

  python scripts/run_agent_one.py
  python scripts/run_agent_one.py AGENT-01
  python scripts/run_agent_one.py AGENT-02
"""
from __future__ import annotations
import json
import sys
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
load_dotenv(root / ".env")

from app.agent import tools as jira  # noqa: E402
from app.agent.analyze import sprint_health_evidence, summarize_sprint_health  # noqa: E402
from app.agent.context import set_allowed_project  # noqa: E402
from app.agent.runner import run_jira_agent  # noqa: E402
from app.agent.trace import format_llm_usage_report, get_traces  # noqa: E402

CASES = json.loads((root / "data/evaluation/agent_cases.json").read_text())
AS_OF = date(2026, 11, 18)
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


def _print_evidence_and_summary(project_key: str, sprint_id: int, allowed_project: str) -> None:
    set_allowed_project(allowed_project)
    issues = jira.get_sprint_issues(project_key, sprint_id)
    evidence = sprint_health_evidence(issues, AS_OF)
    summary = summarize_sprint_health(issues, AS_OF, evidence=evidence)
    print("=== EVIDENCE ===")
    print(json.dumps(evidence, ensure_ascii=False, indent=2))
    print("=== SUMMARY ===")
    print(summary)


def _maybe_sprint_health(traces: list[dict], allowed_project: str) -> None:
    hit = next(
        (t for t in traces if t.get("tool_name") == "get_sprint_issues" and t.get("ok")),
        None,
    )
    if hit is None:
        return
    args = hit["arguments"]
    _print_evidence_and_summary(args["project_key"], args["sprint_id"], allowed_project)


def _append_traces(traces: list[dict]) -> None:
    TRACE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with TRACE_FILE.open("a", encoding="utf-8") as f:
        for t in traces:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
    print(f"=== TRACE FILE ===\nappended {len(traces)} line(s) → {TRACE_FILE}")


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

    before = len(get_traces())
    _maybe_sprint_health(traces, allowed)
    extra = get_traces()[before:]
    if extra:
        print("=== LLM USAGE (summary) ===")
        for t in extra:
            if t.get("kind") == "llm_usage":
                print(format_llm_usage_report(t))
                print("---")
        _append_traces(extra)


def main() -> None:
    scenario_id = sys.argv[1] if len(sys.argv) > 1 else "AGENT-01"
    _run_case(scenario_id)


if __name__ == "__main__":
    main()
