from typing import Annotated
from pydantic import BaseModel, StringConstraints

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
    question: str = Field(min_length=1, description="Search query")
    project_id: str = Field(pattern="^(ALPHA|BETA|GAMMA)$", description="Project to search in")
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


# W4: RAG Q&A schemas
from pydantic import ConfigDict

class AskRequest(BaseModel):
    model_config = ConfigDict(json_schema_extra={
        "example": {
            "question": "What is the UAT sign-off date?",
            "project_id": "ALPHA"
        }
    })

    question: str = Field(min_length=10, max_length=500, description="Question to answer")
    project_id: str = Field(pattern="^(ALPHA|BETA|GAMMA)$", description="Project context")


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
