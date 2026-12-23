"""Checks for structured facts in generated claims and edited report text."""
import re

from app.schemas import DocumentEvidence, JiraEvidence

_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
_ISSUE_KEY = re.compile(r"\b[A-Z][A-Z0-9]+-\d+\b")
_STATUS = re.compile(r"\b(?:Done|In Progress|In Review|To Do|Blocked)\b")
_CITATIONS = re.compile(r"\[([A-Z0-9,: -]+)\](?![\[(])")
_SPRINT_TOTALS = re.compile(
    r"^(?:\d+ issue, \d+ đang ở trạng thái Done, |Total issues: \d+\. Currently marked Done: \d+\.)"
)


def is_sprint_totals_line(line: str) -> bool:
    return _SPRINT_TOTALS.match(line) is not None


def evidence_ref(item: DocumentEvidence | JiraEvidence) -> str:
    if isinstance(item, DocumentEvidence):
        return f"{item.doc_id}:{item.chunk_index}"
    return item.issue_key


def facts_supported(text: str, sources: list[DocumentEvidence | JiraEvidence]) -> bool:
    """Check explicit ISO dates, Jira keys, and literal Jira statuses against cited evidence."""
    docs = [item for item in sources if isinstance(item, DocumentEvidence)]
    issues = [item for item in sources if isinstance(item, JiraEvidence)]
    date_values = {item.due_date.isoformat() for item in issues if item.due_date}
    date_values.update(date for doc in docs for date in _DATE.findall(doc.passage))
    if set(_DATE.findall(text)) - date_values:
        return False

    doc_ids = {doc.doc_id for doc in docs}
    issue_keys = set(_ISSUE_KEY.findall(text)) - doc_ids
    if issue_keys - {item.issue_key for item in issues}:
        return False
    if issues and set(_STATUS.findall(text)) - {item.status for item in issues}:
        return False
    return True


def revision_error(previous: str, content: str, raw_evidence: list[dict]) -> tuple[str, int | None] | None:
    old_lines = {line.strip() for line in previous.splitlines()}
    new_lines = {line.strip() for line in content.splitlines()}
    if {line for line in old_lines if is_sprint_totals_line(line)} - new_lines:
        return "sprint_totals", None
    if not raw_evidence:
        return None
    evidence = {}
    for raw in raw_evidence:
        item = DocumentEvidence.model_validate(raw) if "doc_id" in raw else JiraEvidence.model_validate(raw)
        evidence[evidence_ref(item)] = item

    for number, raw_line in enumerate(content.splitlines(), 1):
        line = raw_line.strip()
        if line in old_lines or not line or line.startswith("# "):
            continue
        refs = [ref.strip() for group in _CITATIONS.findall(line) for ref in group.split(",")]
        if line.startswith("## ") and not refs:
            continue
        if not refs:
            return "missing_citation", number
        if any(ref not in evidence for ref in refs):
            return "unknown_citation", number
        if not facts_supported(_CITATIONS.sub("", line), [evidence[ref] for ref in refs]):
            return "unsupported_fact", number
    return None
