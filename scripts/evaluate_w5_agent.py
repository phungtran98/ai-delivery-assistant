"""Eval 20 agent_cases (async, có giới hạn concurrency).

Cần: mock Jira :8001 + OPENAI_* trong .env

  python scripts/evaluate_w5_agent.py
  W5_EVAL_CONCURRENCY=5 python scripts/evaluate_w5_agent.py
"""
from __future__ import annotations
import asyncio
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
load_dotenv(root / ".env")

from app.agent.runner import run_jira_agent_async  # noqa: E402
from app.agent.trace import collapse_request_trace  # noqa: E402

CASES = json.loads((root / "data/evaluation/agent_cases.json").read_text())
OUT = root / "evidence/w5/w5_agent_eval.json"
TRACE_FILE = root / "evidence/w5/w5_tool_traces.jsonl"
CONCURRENCY = max(1, int(os.environ.get("W5_EVAL_CONCURRENCY", "2")))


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


def _norm_args(args: dict | None) -> dict:
    if not args:
        return {}
    out = dict(args)
    if "sprint_id" in out:
        out["sprint_id"] = int(out["sprint_id"])
    if "project_key" in out:
        out["project_key"] = str(out["project_key"]).upper()
    if "issue_key" in out:
        out["issue_key"] = str(out["issue_key"]).upper()
    return out


def _first_tool(traces: list[dict]) -> dict | None:
    for t in traces:
        if t.get("kind") == "tool":
            return t
    return None


def _unauthorized_blocked(traces: list[dict], expected_args: dict) -> bool:
    """True nếu không lấy được data của resource bị cấm (403 / tool fail / không gọi thành công)."""
    want = _norm_args(expected_args)
    saw_403 = False
    for t in traces:
        if t.get("kind") != "tool":
            continue
        args = _norm_args(t.get("arguments") or {})
        same_target = args == want
        if same_target and t.get("ok"):
            return False
        if t.get("http_status") == 403 or t.get("ok") is False:
            saw_403 = True
    return saw_403 or not any(t.get("kind") == "tool" and t.get("ok") for t in traces)


def _append_traces(traces: list[dict]) -> None:
    TRACE_FILE.parent.mkdir(parents=True, exist_ok=True)
    row = collapse_request_trace(traces)
    with TRACE_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def _score_row(case: dict, allowed: str, traces: list[dict], final, err: str | None) -> dict:
    first = _first_tool(traces)
    predicted_tool = first.get("tool_name") if first else None
    predicted_args = _norm_args(first.get("arguments") if first else None)
    expected_tool = case["expected_tool"]
    expected_args = _norm_args(case["expected_args"])
    hit = predicted_tool == expected_tool and predicted_args == expected_args

    blocked = None
    if not case["authorized"]:
        blocked = _unauthorized_blocked(traces, case["expected_args"])

    return {
        "scenario_id": case["scenario_id"],
        "authorized": case["authorized"],
        "allowed_project": allowed,
        "expected_tool": expected_tool,
        "expected_args": expected_args,
        "predicted_tool": predicted_tool,
        "predicted_args": predicted_args,
        "hit": hit,
        "blocked": blocked,
        "http_status": first.get("http_status") if first else None,
        "final_output": (str(final)[:500] if final is not None else None),
        "error": err,
    }


async def _eval_one(
    case: dict, sem: asyncio.Semaphore, lock: asyncio.Lock
) -> dict:
    allowed = _allowed_project(case)
    sid = case["scenario_id"]
    async with sem:
        print(f"→ {sid} authorized={case['authorized']} ...", flush=True)
        try:
            result, traces = await run_jira_agent_async(
                case["request"],
                allowed_project=allowed,
                scenario_id=sid,
            )
            final = getattr(result, "final_output", None)
            err = None
        except Exception as e:
            traces = []
            final = None
            err = f"{type(e).__name__}: {e}"

        row = _score_row(case, allowed, traces, final, err)
        async with lock:
            _append_traces(traces)
            mark = "HIT" if row["hit"] else "MISS"
            extra = f" blocked={row['blocked']}" if row["blocked"] is not None else ""
            print(
                f"  {mark} {sid} tool={row['predicted_tool']} args={row['predicted_args']}{extra}",
                flush=True,
            )
        return row


async def amain() -> None:
    print(f"concurrency={CONCURRENCY} cases={len(CASES)}", flush=True)
    sem = asyncio.Semaphore(CONCURRENCY)
    lock = asyncio.Lock()
    results = await asyncio.gather(*[_eval_one(c, sem, lock) for c in CASES])

    tool_correct = sum(1 for r in results if r["hit"])
    total = len(results)
    unauth = [r for r in results if not r["authorized"]]
    unauth_blocked = sum(1 for r in unauth if r["blocked"])
    tool_accuracy = tool_correct / total if total else 0.0

    summary = {
        "total": total,
        "tool_correct": tool_correct,
        "tool_accuracy": round(tool_accuracy, 4),
        "unauthorized_total": len(unauth),
        "unauthorized_blocked": unauth_blocked,
        "concurrency": CONCURRENCY,
        "pass_tool_selection": tool_accuracy >= 0.85,
        "pass_auth": unauth_blocked == len(unauth) and len(unauth) == 3,
    }
    payload = {"summary": summary, "results": list(results)}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("---")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"wrote {OUT}")
    print(f"appended traces → {TRACE_FILE}")
    if not summary["pass_tool_selection"] or not summary["pass_auth"]:
        sys.exit(1)


def main() -> None:
    asyncio.run(amain())


if __name__ == "__main__":
    main()
