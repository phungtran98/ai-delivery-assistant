"""Read pipeline and audit lines from the local ask.log file."""
import re
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

_LOG = Path(__file__).resolve().parent.parent / "logs" / "ask.log"
_MAX = 400
_RUN = re.compile(r"report_run=([0-9a-f-]{36})")
_STEP = re.compile(
    r"step=(?P<step>[a-z_]+)(?: attempt=(?P<attempt>\d+))?(?: outcome=(?P<outcome>[a-z_]+))?"
    r"(?: duration_ms=(?P<duration>[\d.]+))?",
)
_PIPELINE_ORDER = ("rag", "jira", "compile_evidence", "draft", "save_draft")
_AUDIT = re.compile(
    r"\bactor=(?P<actor>[A-Za-z0-9_.-]{1,64})"
    r"(?: version=(?P<version>\d+))?"
    r" action=(?P<action>edit|delete|submit|approve|reject|send) outcome=(?P<outcome>[a-z_]+)\b"
)


@dataclass(frozen=True)
class ReportLogBundle:
    pipeline_lines: list[str]
    history_lines: list[str]


@dataclass(frozen=True)
class PipelineStepRow:
    step: str
    outcome: str | None
    attempt: int | None
    duration_ms: float | None
    detail: str | None


def generation_run_id_from_log(report_id: UUID) -> UUID | None:
    if not _LOG.is_file():
        return None
    needle = f"report_id={report_id}"
    found: UUID | None = None
    with _LOG.open(encoding="utf-8", errors="replace") as handle:
        for line in handle:
            if needle not in line or "step=save_draft" not in line:
                continue
            match = _RUN.search(line)
            if match:
                found = UUID(match.group(1))
    return found


def summarize_pipeline(lines: list[str]) -> list[PipelineStepRow]:
    by_step: dict[str, PipelineStepRow] = {}
    for text in lines:
        match = _STEP.search(text)
        if not match:
            continue
        step = match.group("step")
        attempt = int(match.group("attempt")) if match.group("attempt") else None
        outcome = match.group("outcome")
        duration = float(match.group("duration")) if match.group("duration") else None
        detail = None
        if step == "compile_evidence":
            docs = re.search(r"documents=(\d+)", text)
            issues = re.search(r"issues=(\d+)", text)
            missing = re.search(r"missing_sources=([^\s]*)", text)
            parts = []
            if docs:
                parts.append(f"docs={docs.group(1)}")
            if issues:
                parts.append(f"issues={issues.group(1)}")
            if missing and missing.group(1):
                parts.append(f"missing={missing.group(1)}")
            detail = ", ".join(parts) or None
        elif "report_id=" in text:
            detail = "saved"
        by_step[step] = PipelineStepRow(step, outcome, attempt, duration, detail)

    def sort_key(item: PipelineStepRow):
        try:
            return _PIPELINE_ORDER.index(item.step)
        except ValueError:
            return len(_PIPELINE_ORDER)

    return sorted(by_step.values(), key=sort_key)


def _audit_line(text: str, report_needle: str) -> str | None:
    if report_needle not in text:
        return None
    match = _AUDIT.search(text)
    return f"{report_needle} {match.group(0)}" if match else None


def report_log_bundle(*, generation_run_id: UUID | None, report_id: UUID) -> ReportLogBundle:
    if not _LOG.is_file():
        return ReportLogBundle([], [])
    report_needle = f"report_id={report_id}"
    run_needle = f"report_run={generation_run_id}" if generation_run_id is not None else None
    pipeline: list[str] = []
    history_log: list[str] = []
    with _LOG.open(encoding="utf-8", errors="replace") as handle:
        for line in handle:
            text = line.rstrip("\n")
            audit_line = _audit_line(text, report_needle)
            if audit_line:
                history_log.append(audit_line)
                continue
            if not run_needle or run_needle not in text:
                continue
            step = _STEP.search(text)
            if step and step.group("step") in _PIPELINE_ORDER:
                fields = [run_needle, step.group(0)]
                for field in ("documents=\\d+", "issues=\\d+", "missing_sources=(?:rag|jira)(?:,(?:rag|jira))?"):
                    value = re.search(r"\b" + field + r"\b", text)
                    if value:
                        fields.append(value.group(0))
                if step.group("step") == "save_draft" and report_needle in text:
                    fields.append(report_needle)
                pipeline.append(" ".join(fields))
    return ReportLogBundle(pipeline[-_MAX:], history_log[-20:])
