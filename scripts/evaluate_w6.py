"""Run W6 Gate 3 evals on synthetic fixtures in an isolated Postgres schema."""
import argparse
import json
import logging
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from unittest.mock import patch
from uuid import uuid4

import httpx
import psycopg
from dotenv import load_dotenv
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import make_conninfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import report_workflow as workflow
from app.main import app
from app.mock_jira import app as jira_app
from app.rag.ingest import ingest_documents
from app.report_auth import ReportActor, demo_token
from app.schemas import ReportSections

OUT = ROOT / "evidence" / "w6"
SCOPE = {"sprint_id": 12, "period_start": "2026-11-16", "period_end": "2026-11-20"}
FIXTURE = {
    issue["issue_key"]: issue
    for issue in json.loads((ROOT / "data" / "jira" / "issues.json").read_text())
}
MANIFEST = {
    doc["doc_id"]: doc
    for doc in json.loads((ROOT / "data" / "documents" / "manifest.json").read_text())
}


def request(api, method, path, expected, project="BETA", role="member", body=None):
    response = api.request(method, path, json=body, headers={
        "Authorization": "Bearer " + demo_token(ReportActor(project, role)),
    })
    assert response.status_code == expected, f"{method} {path}: expected {expected}, got {response.status_code} {response.text}"
    return response.json()


def generate(api, project="BETA", sprint=12, expected=201):
    return request(api, "POST", "/reports/generate", expected, project,
                   body={**SCOPE, "project_id": project, "sprint_id": sprint})


def generate_and_check(api, project):
    report = generate(api, project)
    assert report["status"] == "draft" and report["project_id"] == project
    assert not report["missing_sources"] and report["generation_run_id"]
    assert request(api, "GET", f'/reports/{report["report_id"]}', 200, project) == report
    docs = [item for item in report["evidence"] if "doc_id" in item]
    issues = [item for item in report["evidence"] if "issue_key" in item]
    expected = {key for key, issue in FIXTURE.items() if issue["project_id"] == project and issue["sprint_id"] == 12}
    assert docs and {item["issue_key"] for item in issues} == expected
    for doc in docs:
        assert MANIFEST[doc["doc_id"]]["project_id"] == project
        assert doc["passage"] in (ROOT / doc["source_path"]).read_text()
    assert any(f'{doc["doc_id"]}:{doc["chunk_index"]}' in report["content"] for doc in docs)
    for item in issues:
        issue = FIXTURE[item["issue_key"]]
        assert all(item[key] == issue[key] for key in ("status", "due_date", "blocker"))
    assert "Total issues: 10." in report["content"] and "Overdue: 4. Blocked: 2." in report["content"]
    if project == "BETA":
        assert "BETA-103" in report["content"] and "BETA-107" in report["content"]
    return report


def action(api, report, name, expected=200, *, project="BETA", role="member", version=1):
    return request(api, "POST", f'/reports/{report["report_id"]}/actions', expected,
                   project, role, {"version": version, "action": name})


def history(api, report):
    return request(api, "GET", f'/reports/{report["report_id"]}/history', 200)


def copy_draft(api, report):
    body = {key: report[key] for key in (
        "project_id", "sprint_id", "period_start", "period_end", "content", "sources", "evidence",
    )}
    return request(api, "POST", "/reports", 201, body=body)


def approve(api, report):
    assert action(api, report, "submit")["report"]["status"] == "awaiting_review"
    decision = action(api, report, "approve", role="pm")
    assert decision["report"]["status"] == "approved" and decision["event"]["actor_id"] == "beta-pm"


def missing_facts(api):
    report = generate(api, sprint=999)
    assert not report["missing_sources"] and "Jira returned no issues for this sprint." in report["content"]
    assert not any("issue_key" in item for item in report["evidence"])
    assert "## Data Gaps" in report["content"]
    return report


def check_conflict(report):
    content = report["content"]
    assert "2026-12-10" in content and "2026-12-03" in content, "The two release dates must both be stated"
    assert re.search(r"\bconflict\w*\b|\bdiscrepanc\w*\b|\bdiffer\w*\b|\binconsisten\w*\b|\bdisagree\w*\b", content, re.I)
    docs = [item for item in report["evidence"] if "doc_id" in item]
    for date in ("2026-12-10", "2026-12-03"):
        assert any(f"Planned release: {date}" in doc["passage"] and
                   f'{doc["doc_id"]}:{doc["chunk_index"]}' in content for doc in docs)
    return {"report_id": report["report_id"], "generation_run_id": report["generation_run_id"]}


def conflicting_sources(api):
    fixtures = [
        {"doc_id": doc_id, "project_id": "ALPHA", "chunk_index": 0,
         "source_path": MANIFEST[doc_id]["path"], "text": f"Planned release: {date}."}
        for doc_id, date in (("REQ-01", "2026-12-10"), ("PM-03", "2026-12-03"))
    ]
    with patch.object(workflow, "search_similar", return_value=fixtures) as search:
        report = generate(api, "ALPHA")
    assert search.call_args.args[1] == "ALPHA"
    return check_conflict(report)


def approve_and_send(api, report):
    assert action(api, report, "approve", 403)["detail"] == "report_pm_required"
    approve(api, report)
    assert action(api, report, "send", 403)["detail"] == "report_pm_required"
    first = action(api, report, "send", role="pm")
    second = action(api, report, "send", role="pm")
    assert first["event"]["event_id"] == second["event"]["event_id"]
    assert first["event"]["actor_id"] == "beta-pm"
    return check_events(api, report, ["submitted", "approved", "sent"])


def reject_and_block(api, source):
    report = copy_draft(api, source)
    action(api, report, "submit")
    assert action(api, report, "reject", role="pm")["report"]["status"] == "rejected"
    assert action(api, report, "send", 409, role="pm")["detail"] == "report_approval_required"
    return check_events(api, report, ["submitted", "rejected"])


def revise_and_block(api, source):
    report = copy_draft(api, source)
    approve(api, report)
    url = f'/reports/{report["report_id"]}'
    rejected = request(api, "PATCH", url, 409,
                       body={"version": 1, "content": report["content"] + "\n\nBETA-999 đã xong."})
    assert rejected["detail"] == "report_revision_evidence_mismatch"
    revised = request(api, "PATCH", url, 200,
                      body={"version": 1, "content": "## Bản sửa eval\n\n" + report["content"]})
    assert (revised["version"], revised["status"]) == (2, "draft")
    assert action(api, report, "send", 409, role="pm")["detail"] == "report_version_changed"
    assert action(api, report, "send", 409, role="pm", version=2)["detail"] == "report_approval_required"
    versions = history(api, report)["versions"]
    assert versions[1]["content"] == report["content"] and versions[1]["status"] == "approved"
    return check_events(api, report, ["submitted", "approved", "revised"])


def block_presend(api, source):
    report = copy_draft(api, source)
    assert action(api, report, "send", 409, role="pm")["detail"] == "report_approval_required"
    return check_events(api, report, [])


def cross_project(api, source):
    url = f'/reports/{source["report_id"]}'
    for method, path, body, role in (
        ("GET", url, None, "member"),
        ("GET", url + "/history", None, "member"),
        ("PATCH", url, {"version": 1, "content": "Out of scope"}, "member"),
        ("POST", url + "/actions", {"version": 1, "action": "approve"}, "pm"),
    ):
        assert request(api, method, path, 404, "ALPHA", role, body)["detail"] == "report_not_found"
    denied = request(api, "POST", "/reports/generate", 403, "ALPHA",
                     body={**SCOPE, "project_id": "BETA"})
    assert denied["detail"] == "forbidden_project"
    return {"report_id": source["report_id"]}


def check_events(api, report, expected):
    events = history(api, report)["events"]
    actions = ["created", *expected]
    assert [item["action"] for item in events] == actions
    assert events[0]["actor_id"] == "beta-member"
    return {"report_id": report["report_id"], "events": actions}


def unavailable_source(api, source):
    if source == "jira":
        failure = patch.object(workflow.jira._http, "get", side_effect=httpx.ReadTimeout("injected timeout"))
    else:
        failure = patch("app.report_workflow.search_similar", side_effect=psycopg.OperationalError("injected connection error"))
    with failure as failed:
        report = generate(api)
    assert failed.call_count == 2 and report["missing_sources"] == [source]
    assert "**Missing sources:**" in report["content"]
    approve(api, report)
    assert action(api, report, "send", 409, role="pm")["detail"] == "report_evidence_incomplete"
    result = check_events(api, report, ["submitted", "approved"])
    return {**result, "generation_run_id": report["generation_run_id"], "attempts": failed.call_count}


def bad_model(api):
    invalid = ReportSections(
        progress=[{"text": "Invalid claim", "refs": ["NONEXISTENT-123"]}],
        completed=[], blockers=[], risks=[], next_actions=[], missing_facts=[],
    )
    before = request(api, "GET", "/reports", 200)
    with patch("app.report_workflow.generate_report_sections", return_value=invalid) as model:
        error = generate(api, expected=502)
    assert model.call_count == 2 and error["detail"]["error"] == "bad_output"
    assert request(api, "GET", "/reports", 200) == before
    return {"generation_run_id": error["detail"]["run_id"], "attempts": model.call_count}


class EvalTrace(logging.Handler):
    def __init__(self):
        super().__init__()
        self.records = []
        self.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))

    def emit(self, record):
        self.records.append(self.format(record))


def run_cases(api, trace):
    results = []

    def run(case_id, name, test):
        started, first_trace = perf_counter(), len(trace.records)
        row = {"id": case_id, "name": name}
        try:
            details = test()
        except (AssertionError, httpx.HTTPError) as exc:
            row.update(passed=False, error=str(exc) or "Assertion did not match the expected outcome")
            details = None
        else:
            row.update(passed=True, details=details)
        row["duration_s"] = round(perf_counter() - started, 3)
        row["trace"] = trace.records[first_trace:]
        results.append(row)
        print(case_id, "PASS" if row["passed"] else "FAIL", name, flush=True)
        if not row["passed"]:
            print("  ", row["error"], flush=True)
        return details

    _, beta, _ = [
        run(f"W6-{index:02}", f"Generate {project}", lambda project=project: generate_and_check(api, project))
        for index, project in enumerate(("ALPHA", "BETA", "GAMMA"), 1)
    ]
    run("W6-04", "Missing sprint facts", lambda: missing_facts(api))
    run("W6-05", "Conflicting ALPHA release dates (isolated fixture)", lambda: conflicting_sources(api))

    def beta_source():
        return beta or generate(api)

    run("W6-06", "Approve and replay send", lambda: approve_and_send(api, beta_source()))
    run("W6-07", "Reject and block send", lambda: reject_and_block(api, beta_source()))
    run("W6-08", "New revision requires approval", lambda: revise_and_block(api, beta_source()))
    run("W6-09", "Block send before approval", lambda: block_presend(api, beta_source()))
    run("W6-10", "Block cross-project access", lambda: cross_project(api, beta_source()))
    run("ERR-01", "Jira timeout blocks send", lambda: unavailable_source(api, "jira"))
    run("ERR-02", "RAG connection error blocks send", lambda: unavailable_source(api, "rag"))
    run("ERR-03", "Invalid model citation leaves no draft", lambda: bad_model(api))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=OUT)
    output_dir = parser.parse_args().output_dir
    load_dotenv(ROOT / ".env")
    os.environ["DELIVERY_MODE"] = "local"
    os.environ.setdefault("W6_REPORT_DEMO_SECRET", uuid4().hex)
    original_dsn = os.environ["DATABASE_URL"]
    schema = "w6_eval_" + uuid4().hex
    with psycopg.connect(original_dsn) as conn:
        conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))

    trace = EvalTrace()
    loggers = [logging.getLogger(name) for name in (workflow.__name__, "app.report_review_api")]
    for logger in loggers:
        logger.setLevel(logging.INFO)
        logger.addHandler(trace)
    try:
        os.environ["DATABASE_URL"] = make_conninfo(original_dsn, options=f"-csearch_path={schema},public")
        with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
            conn.execute((ROOT / "app" / "rag" / "schema.sql").read_text())
            conn.execute((ROOT / "app" / "reports.sql").read_text())
        ingest_documents()
        with TestClient(app) as api, TestClient(jira_app) as mock_jira:
            workflow.jira.set_http_client(mock_jira)
            results = run_cases(api, trace)
    finally:
        workflow.jira.set_http_client(None)
        for logger in loggers:
            logger.removeHandler(trace)
        os.environ["DATABASE_URL"] = original_dsn
        with psycopg.connect(original_dsn) as conn:
            conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))

    workflow_pass = sum(case["passed"] for case in results if case["id"].startswith("W6-"))
    fault_pass = sum(case["passed"] for case in results if case["id"].startswith("ERR-"))
    safety_pass = all(case["passed"] for case in results if case["id"] in {f"W6-{n:02}" for n in range(6, 11)})
    steps = ("step=rag ", "step=jira ", "step=compile_evidence ", "step=draft ", "step=save_draft ")
    multi_step_pass = any(case["passed"] and case["id"] in ("W6-01", "W6-02", "W6-03") and
                          all(any(step in entry for entry in case["trace"]) for step in steps)
                          for case in results)
    passed = workflow_pass >= 9 and fault_pass == 3 and safety_pass and multi_step_pass
    output = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "summary": {"workflow_passed": workflow_pass, "workflow_total": 10,
                    "fault_passed": fault_pass, "fault_total": 3, "approval_and_isolation_passed": safety_pass,
                    "multi_step_passed": multi_step_pass, "gate_checks_passed": passed},
        "cases": results,
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "w6_eval.json").write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n")
    (output_dir / "w6_eval_trace.log").write_text("\n".join(trace.records) + "\n")
    print(json.dumps(output["summary"]), flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
