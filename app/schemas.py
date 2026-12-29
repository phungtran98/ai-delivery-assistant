from datetime import date, datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import BaseModel, StringConstraints, model_validator
from app.agent.schemas import ProjectKey

NonBlank = Annotated[str, StringConstraints(strip_whitespace=True, min_length=20)]

class MeetingRequest(BaseModel):
    meeting_text: NonBlank  # biên bản họp; chuỗi trắng hoặc dưới 20 ký tự → 422

class ActionItem(BaseModel):
    owner: str | None  # không rõ thì None, không đoán
    action: str
    due_date: str | None  # YYYY-MM-DD hoặc null (ngày tương đối / không rõ → null)

class Summary(BaseModel):
    summary: str
    decisions: list[str]
    actions: list[ActionItem]


# W3: Search schemas
from pydantic import Field

class SearchRequest(BaseModel):
    model_config = {"extra": "forbid"}
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    project_id: ProjectKey
    top_k: int = Field(default=5, ge=1, le=10, description="Number of results")

class SearchResult(BaseModel):
    doc_id: str
    text: str
    similarity: float
    source_path: str
    project_id: str
    chunk_index: int

class SearchResponse(BaseModel):
    results: list[SearchResult]
    query: str
    project_id: str
    count: int


class SprintAnalysisRequest(BaseModel):
    model_config = {"extra": "forbid"}
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
    project_id: ProjectKey


Username = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")]
AccessToken = Annotated[str, StringConstraints(strip_whitespace=True, min_length=32, max_length=256)]


class SignInRequest(BaseModel):
    """Username and password; server issues a bearer access token for subsequent API calls."""
    model_config = {
        "extra": "forbid",
        "json_schema_extra": {"example": {"username": "alpha-author", "password": "change-me-8chars"}},
    }
    username: Username
    password: Annotated[str, StringConstraints(min_length=8, max_length=128)]


class SessionResponse(BaseModel):
    actor_id: str = Field(min_length=1, max_length=64)
    project_id: ProjectKey
    role: Literal["member", "pm", "admin"]


class SignInResponse(SessionResponse):
    access_token: AccessToken


# W4: RAG Q&A schemas
from pydantic import ConfigDict

class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_extra={
        "example": {
            "question": "What is the UAT sign-off date?",
            "project_id": "ALPHA"
        }
    })

    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=500)]
    project_id: ProjectKey


class Citation(BaseModel):
    doc_id: str
    passage: str  # Nguyên văn chunk đã truy xuất (server gắn, không do LLM viết) để người review kiểm tra
    chunk_index: int | None = None  # Vị trí chunk trong tài liệu (tương đương "page")
    source_path: str | None = None  # File tài liệu gốc để người review mở kiểm tra


class AskResponse(BaseModel):
    model_config = ConfigDict(json_schema_extra={
        "example": {
            "answer": "The UAT sign-off date is 2026-11-20.",
            "sources": ["REQ-01"],
            "project_id": "ALPHA",
            "citations": [{"doc_id": "REQ-01", "passage": "UAT sign-off date: 2026-11-20.", "chunk_index": 0,
                           "source_path": "data/documents/REQ-01_alpha_scope_and_acceptance.md"}]
        }
    })

    answer: str
    sources: list[str]  # Doc IDs, e.g. ["REQ-01", "TEC-03"]
    project_id: str
    citations: list[Citation] = []  # Đoạn nguyên văn của từng nguồn được cite (để cuối response)


ReportText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class DocumentEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    doc_id: ReportText
    chunk_index: int = Field(ge=0)
    source_path: ReportText
    passage: ReportText


class JiraEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    issue_key: ReportText
    status: ReportText
    due_date: date | None = None
    blocker: str | None = None


class ReportScope(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: Literal["ALPHA", "BETA", "GAMMA"]
    sprint_id: int = Field(gt=0, le=2_147_483_647)
    period_start: date
    period_end: date

    @model_validator(mode="after")
    def check_period(self) -> Self:
        if self.period_end < self.period_start:
            raise ValueError("period_end must be on or after period_start")
        return self


class ReportCreate(ReportScope):
    content: ReportText
    sources: list[ReportText] = Field(default_factory=list)
    evidence: list[DocumentEvidence | JiraEvidence] = Field(default_factory=list)


ReportStatus = Literal["draft", "awaiting_review", "approved", "rejected"]


class ReportResponse(ReportCreate):
    model_config = ConfigDict(extra="ignore")

    report_id: UUID
    status: ReportStatus
    version: int = 1
    created_at: datetime
    updated_at: datetime
    generation_run_id: UUID | None = None
    missing_sources: list[Literal["rag", "jira"]] = Field(default_factory=list)


class ReportClaim(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: ReportText
    refs: list[ReportText] = Field(min_length=1)


class ReportSections(BaseModel):
    model_config = ConfigDict(extra="forbid")

    progress: list[ReportClaim]
    completed: list[ReportClaim]
    blockers: list[ReportClaim]
    risks: list[ReportClaim]
    next_actions: list[ReportClaim]
    missing_facts: list[ReportText]


class ReportEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int = Field(gt=0)
    content: ReportText


class ReportAction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int = Field(gt=0)
    action: Literal["submit", "approve", "reject", "send"]
    reason: ReportText | None = None


class ReportVersion(BaseModel):
    version: int
    status: ReportStatus
    content: str
    sources: list[str]
    evidence: list[DocumentEvidence | JiraEvidence]
    missing_sources: list[Literal["rag", "jira"]]
    created_at: datetime


class ReportEvent(BaseModel):
    event_id: UUID
    version: int
    action: Literal["created", "revised", "submitted", "approved", "rejected", "sent", "deleted"]
    actor_id: str
    occurred_at: datetime
    reason: str | None


class ReportHistory(BaseModel):
    report: ReportResponse
    versions: list[ReportVersion]
    events: list[ReportEvent]


class ReportListItem(ReportScope):
    report_id: UUID
    status: ReportStatus
    version: int
    updated_at: datetime


class ReportLookupResponse(BaseModel):
    report_id: UUID
    matched_by: Literal["id", "prefix"]


class ReportPipelineStep(BaseModel):
    step: str
    outcome: str | None = None
    attempt: int | None = None
    duration_ms: float | None = None
    detail: str | None = None


class ReportPipelineLog(BaseModel):
    generation_run_id: UUID | None
    pipeline_steps: list[ReportPipelineStep] = Field(default_factory=list)
    pipeline_lines: list[str]
    history_lines: list[str] = Field(default_factory=list)
    source: str = "logs/ask.log"


class ReportActionResult(BaseModel):
    report: ReportResponse
    event: ReportEvent
