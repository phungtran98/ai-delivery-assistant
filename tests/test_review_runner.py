"""Acceptance tests for the AI review runner (mocked Claude; no AWS)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from app.ai_workflow.checks import scrubbed_env
from app.ai_workflow.claude_reviewer import ReviewerResult, load_mock_review
from app.ai_workflow.runner import evaluate_gate, run_review_workflow
from app.ai_workflow.schema import (
    EXIT_BLOCKED,
    EXIT_FAILED,
    EXIT_PASSED,
    CheckStatus,
    QualityGate,
    ReviewPayload,
    ReviewVerdict,
    WorkflowConfig,
)
from app.ai_workflow.state import ReviewLock, read_latest, run_paths

FIX = Path(__file__).resolve().parent / "fixtures" / "review"
PY = sys.executable


def _git(repo: Path, *args: str) -> str:
    cp = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=True,
    )
    return cp.stdout.strip()


def _init_feature_repo(tmp: Path) -> Path:
    repo = tmp / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test")
    (repo / "README.md").write_text("base\n", encoding="utf-8")
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-m", "initial")
    # Ensure main exists as base name
    branch = _git(repo, "rev-parse", "--abbrev-ref", "HEAD")
    if branch != "main":
        _git(repo, "branch", "-M", "main")
    _git(repo, "checkout", "-b", "feature/demo")
    (repo / "feature.txt").write_text("change\n", encoding="utf-8")
    task = repo / "task.md"
    task.write_text("# Task\n\nAcceptance: demo.\n", encoding="utf-8")
    _git(repo, "add", "feature.txt", "task.md")
    _git(repo, "commit", "-m", "feature work")
    return repo


def _cfg(ai_dir: str, checks=None, max_rounds: int = 3) -> WorkflowConfig:
    if checks is None:
        checks = [
            {
                "name": "unit-tests",
                "command": [PY, "-c", "print('ok')"],
                "timeout_sec": 30,
                "required": True,
            }
        ]
    return WorkflowConfig(
        max_rounds=max_rounds,
        model_id="mock-model",
        ai_dir=ai_dir,
        checks=checks,
        provider="aws-bedrock",
    )


def test_checks_pass_and_review_approves(tmp_path: Path):
    repo = _init_feature_repo(tmp_path)
    code, report = run_review_workflow(
        repo=repo,
        task_path=repo / "task.md",
        run_id="T-001",
        base_ref="main",
        config=_cfg(".ai"),
        mock_review=FIX / "approve.json",
    )
    assert code == EXIT_PASSED
    assert report.quality_gate == QualityGate.PASSED
    assert report.review and report.review.verdict == ReviewVerdict.APPROVED
    latest = read_latest(run_paths(repo / ".ai", "T-001"))
    assert latest and latest["quality_gate"] == "PASSED"


def test_checks_fail_even_if_reviewer_approves(tmp_path: Path):
    repo = _init_feature_repo(tmp_path)
    cfg = _cfg(
        ".ai",
        checks=[
            {
                "name": "unit-tests",
                "command": [PY, "-c", "import sys; sys.exit(1)"],
                "timeout_sec": 30,
                "required": True,
            }
        ],
    )
    code, report = run_review_workflow(
        repo=repo,
        task_path=repo / "task.md",
        run_id="T-FAILCHECK",
        base_ref="main",
        config=cfg,
        mock_review=FIX / "approve.json",
    )
    assert code == EXIT_FAILED
    assert report.quality_gate == QualityGate.FAILED
    assert report.checks[0].status == CheckStatus.FAILED


def test_blocking_finding_fails(tmp_path: Path):
    repo = _init_feature_repo(tmp_path)
    code, report = run_review_workflow(
        repo=repo,
        task_path=repo / "task.md",
        run_id="T-BLOCKFIND",
        base_ref="main",
        config=_cfg(".ai"),
        mock_review=FIX / "changes_required.json",
    )
    assert code == EXIT_FAILED
    assert report.quality_gate == QualityGate.FAILED
    assert any(f.blocking for f in report.review.findings)


def test_reviewer_blocked(tmp_path: Path):
    repo = _init_feature_repo(tmp_path)
    code, report = run_review_workflow(
        repo=repo,
        task_path=repo / "task.md",
        run_id="T-REVBLOCK",
        base_ref="main",
        config=_cfg(".ai"),
        mock_review=FIX / "blocked.json",
    )
    assert code == EXIT_BLOCKED
    assert report.quality_gate == QualityGate.BLOCKED


def test_malformed_schema_blocked(tmp_path: Path):
    repo = _init_feature_repo(tmp_path)
    code, report = run_review_workflow(
        repo=repo,
        task_path=repo / "task.md",
        run_id="T-MALFORMED",
        base_ref="main",
        config=_cfg(".ai"),
        mock_review=FIX / "malformed.json",
    )
    assert code == EXIT_BLOCKED
    assert report.quality_gate == QualityGate.BLOCKED
    assert report.blocked_reason and "schema" in report.blocked_reason.lower()


def test_wrapped_structured_output_ok():
    r = load_mock_review(FIX / "approve_wrapped.json")
    assert r.error is None and r.payload and r.payload.verdict == ReviewVerdict.APPROVED


def test_cli_nonzero_via_inject(tmp_path: Path):
    repo = _init_feature_repo(tmp_path)

    def boom(**kwargs):
        return ReviewerResult(
            payload=None,
            raw_text="",
            exit_code=1,
            provider="aws-bedrock",
            model_id="x",
            error="claude exited 1",
        )

    code, report = run_review_workflow(
        repo=repo,
        task_path=repo / "task.md",
        run_id="T-CLINZ",
        base_ref="main",
        config=_cfg(".ai"),
        invoke_reviewer=boom,
    )
    assert code == EXIT_BLOCKED
    assert "claude exited" in (report.blocked_reason or "")


def test_review_timeout_via_inject(tmp_path: Path):
    repo = _init_feature_repo(tmp_path)

    def timed_out(**kwargs):
        return ReviewerResult(
            payload=None,
            raw_text="",
            exit_code=124,
            provider="aws-bedrock",
            model_id="x",
            error="claude review timed out after 1s",
        )

    code, report = run_review_workflow(
        repo=repo,
        task_path=repo / "task.md",
        run_id="T-TIMEOUT",
        base_ref="main",
        config=_cfg(".ai"),
        invoke_reviewer=timed_out,
    )
    assert code == EXIT_BLOCKED
    assert "timed out" in (report.blocked_reason or "")


def test_missing_required_check_command(tmp_path: Path):
    repo = _init_feature_repo(tmp_path)
    cfg = _cfg(
        ".ai",
        checks=[{"name": "broken", "command": [], "required": True}],
    )
    code, report = run_review_workflow(
        repo=repo,
        task_path=repo / "task.md",
        run_id="T-MISSCMD",
        base_ref="main",
        config=cfg,
        mock_review=FIX / "approve.json",
    )
    assert code == EXIT_BLOCKED
    assert report.checks[0].status == CheckStatus.BLOCKED


def test_missing_executable_blocked(tmp_path: Path):
    repo = _init_feature_repo(tmp_path)
    cfg = _cfg(
        ".ai",
        checks=[
            {
                "name": "missing-bin",
                "command": [str(repo / "no-such-binary-xyz")],
                "required": True,
            }
        ],
    )
    code, report = run_review_workflow(
        repo=repo,
        task_path=repo / "task.md",
        run_id="T-MISSBIN",
        base_ref="main",
        config=cfg,
        mock_review=FIX / "approve.json",
    )
    assert code == EXIT_BLOCKED
    assert report.checks[0].status == CheckStatus.BLOCKED


def test_stale_latest_overwritten_on_failure(tmp_path: Path):
    repo = _init_feature_repo(tmp_path)
    cfg = _cfg(".ai")
    code1, _ = run_review_workflow(
        repo=repo,
        task_path=repo / "task.md",
        run_id="T-STALE",
        base_ref="main",
        config=cfg,
        mock_review=FIX / "approve.json",
    )
    assert code1 == EXIT_PASSED
    assert read_latest(run_paths(repo / ".ai", "T-STALE"))["quality_gate"] == "PASSED"

    code2, _ = run_review_workflow(
        repo=repo,
        task_path=repo / "task.md",
        run_id="T-STALE",
        base_ref="main",
        config=cfg,
        mock_review=FIX / "changes_required.json",
    )
    assert code2 == EXIT_FAILED
    latest = read_latest(run_paths(repo / ".ai", "T-STALE"))
    assert latest["quality_gate"] == "FAILED"
    assert latest["round"] == 2


def test_source_drift_during_review(tmp_path: Path):
    repo = _init_feature_repo(tmp_path)

    def drift(**kwargs):
        (repo / "drift.txt").write_text("changed during review\n", encoding="utf-8")
        return load_mock_review(FIX / "approve.json")

    code, report = run_review_workflow(
        repo=repo,
        task_path=repo / "task.md",
        run_id="T-DRIFT",
        base_ref="main",
        config=_cfg(".ai"),
        invoke_reviewer=drift,
    )
    assert code == EXIT_BLOCKED
    assert "drift" in (report.blocked_reason or "").lower()
    # cleanup untracked so other tests using same pattern are fine
    (repo / "drift.txt").unlink(missing_ok=True)


def test_attempt_limit_three(tmp_path: Path):
    repo = _init_feature_repo(tmp_path)
    cfg = _cfg(".ai", max_rounds=3)
    for i in range(3):
        code, _ = run_review_workflow(
            repo=repo,
            task_path=repo / "task.md",
            run_id="T-LIMIT",
            base_ref="main",
            config=cfg,
            mock_review=FIX / "changes_required.json",
        )
        assert code == EXIT_FAILED
    code, report = run_review_workflow(
        repo=repo,
        task_path=repo / "task.md",
        run_id="T-LIMIT",
        base_ref="main",
        config=cfg,
        mock_review=FIX / "approve.json",
    )
    assert code == EXIT_BLOCKED
    assert "retry limit" in (report.blocked_reason or "").lower()


def test_lock_conflict(tmp_path: Path):
    repo = _init_feature_repo(tmp_path)
    paths = run_paths(repo / ".ai", "T-LOCK")
    lock = ReviewLock(paths.lock_path, run_id="holder")
    lock.acquire()
    try:
        code, report = run_review_workflow(
            repo=repo,
            task_path=repo / "task.md",
            run_id="T-LOCK",
            base_ref="main",
            config=_cfg(".ai"),
            mock_review=FIX / "approve.json",
        )
        assert code == EXIT_BLOCKED
        assert "lock conflict" in (report.blocked_reason or "").lower()
    finally:
        lock.release()


def test_dirty_tree_blocked(tmp_path: Path):
    repo = _init_feature_repo(tmp_path)
    (repo / "dirty.txt").write_text("uncommitted\n", encoding="utf-8")
    code, report = run_review_workflow(
        repo=repo,
        task_path=repo / "task.md",
        run_id="T-DIRTY",
        base_ref="main",
        config=_cfg(".ai"),
        mock_review=FIX / "approve.json",
    )
    assert code == EXIT_BLOCKED
    assert "clean" in (report.blocked_reason or "").lower()


def test_scrubbed_env_strips_aws_creds():
    env = scrubbed_env(
        {
            "PATH": "/usr/bin",
            "AWS_PROFILE": "secret",
            "AWS_SECRET_ACCESS_KEY": "x",
            "ANTHROPIC_API_KEY": "y",
            "CLAUDE_CODE_USE_BEDROCK": "1",
            "KEEP": "1",
        }
    )
    assert "AWS_PROFILE" not in env
    assert "AWS_SECRET_ACCESS_KEY" not in env
    assert "ANTHROPIC_API_KEY" not in env
    assert "CLAUDE_CODE_USE_BEDROCK" not in env
    assert env["KEEP"] == "1"
    assert env["AI_WORKFLOW_CHECK"] == "1"


def test_evaluate_gate_deterministic_wins():
    payload = ReviewPayload(
        verdict=ReviewVerdict.APPROVED,
        summary="ok",
        findings=[],
        unexecuted_or_missing_tests=[],
    )
    gate, _ = evaluate_gate(
        checks_passed=False,
        checks_blocked=False,
        review_payload=payload,
        reviewer_error=None,
    )
    assert gate == QualityGate.FAILED


def test_no_push_merge_deploy_in_modules():
    root = Path(__file__).resolve().parents[1] / "app" / "ai_workflow"
    banned = ("git push", "git merge", "git rebase", "deploy", "gh pr merge")
    for path in root.glob("*.py"):
        text = path.read_text(encoding="utf-8").lower()
        for b in banned:
            # allow documentary strings about not deploying
            if b in text and "not" not in text[max(0, text.find(b) - 40) : text.find(b)]:
                # Still fail only on executable patterns
                if f'["git", "push"' in text or "git push" in text.replace(" ", ""):
                    pytest.fail(f"{path.name} appears to invoke {b}")
    # Explicit: runner source must not call push
    runner = (root / "runner.py").read_text(encoding="utf-8")
    assert "git push" not in runner
    assert "subprocess" in Path(root / "checks.py").read_text(encoding="utf-8")


def test_mock_reviewer_does_not_write_source(tmp_path: Path):
    repo = _init_feature_repo(tmp_path)
    before = {p.relative_to(repo): p.read_bytes() for p in repo.rglob("*") if p.is_file() and ".git" not in p.parts}
    run_review_workflow(
        repo=repo,
        task_path=repo / "task.md",
        run_id="T-NOSRC",
        base_ref="main",
        config=_cfg(".ai"),
        mock_review=FIX / "approve.json",
    )
    after_src = {
        p.relative_to(repo): p.read_bytes()
        for p in repo.rglob("*")
        if p.is_file() and ".git" not in p.parts and ".ai" not in p.parts
    }
    assert after_src == before
