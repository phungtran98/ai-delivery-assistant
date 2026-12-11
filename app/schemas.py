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
