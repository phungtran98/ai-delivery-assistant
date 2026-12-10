import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from app.schemas import MeetingRequest, Summary
from app.scoring import check
from app.services.llm import analyze, judge_summary, LLMError

from app.rag.retriever import search_similar
from app.schemas import SearchRequest, SearchResponse, SearchResult, AskRequest, AskResponse
from app.rag.prompts import RAG_SYSTEM_PROMPT, build_rag_prompt
from app.services.llm import generate_rag_answer

app = FastAPI(title="Delivery Assistant W2")

ROOT = Path(__file__).resolve().parent.parent
CASES_FILE = ROOT / "data/w2/meeting_cases.json"
DEMO_PAGE = Path(__file__).resolve().parent / "static/demo.html"

# Bảng map lỗi sang HTTP theo mục "Việc cần chốt" trong checklist
STATUS = {"timeout": 504, "rate_limit": 429, "upstream": 502, "bad_output": 502}


class CompareRequest(BaseModel):
    case_id: str
    predicted: Summary


class JudgeSummaryRequest(BaseModel):
    expected_summary: str
    predicted_summary: str


def load_cases():
    return json.loads(CASES_FILE.read_text(encoding="utf-8"))


@app.post("/analyze-meeting", response_model=Summary)
def analyze_meeting(req: MeetingRequest):
    try:
        return analyze(req.meeting_text)
    except LLMError as e:
        raise HTTPException(status_code=STATUS[e.kind], detail=e.kind)


@app.get("/demo", response_class=HTMLResponse)
def demo_page():
    return DEMO_PAGE.read_text(encoding="utf-8")


@app.get("/demo-api/cases")
def demo_cases():
    cases = load_cases()
    return [{"id": c["id"], "title": c["title"], "group": c["group"], "input": c["input"]} for c in cases]


@app.post("/demo-api/compare")
def demo_compare(req: CompareRequest):
    case = next((c for c in load_cases() if c["id"] == req.case_id), None)
    if case is None:
        raise HTTPException(status_code=404, detail="case_not_found")
    got = req.predicted.model_dump()
    reason = check(case["expected"], got)
    return {
        "pass": reason == "",
        "reason": reason,
        "expected": case["expected"],
    }


@app.post("/demo-api/judge-summary")
def demo_judge_summary(req: JudgeSummaryRequest):
    # Chỉ so nghĩa summary; không đổi PASS/FAIL từ check()
    try:
        result = judge_summary(req.expected_summary, req.predicted_summary)
    except LLMError as e:
        raise HTTPException(status_code=STATUS[e.kind], detail=e.kind)
    return {
        "same_meaning": result["same_meaning"],
        "expected_summary": req.expected_summary,
        "predicted_summary": req.predicted_summary,
    }


@app.post("/search", response_model=SearchResponse)
def search_documents(req: SearchRequest):
    """
    Semantic search trong documents của project

    - **question**: Câu hỏi tìm kiếm
    - **project_id**: ALPHA, BETA, hoặc GAMMA
    - **top_k**: Số kết quả trả về (default 5, max 10)

    Returns:
        Top-K chunks có similarity cao nhất, chỉ từ project được chỉ định

    Security:
        Filter project_id trong SQL WHERE clause để đảm bảo không leak cross-project
    """
    try:
        results = search_similar(req.question, req.project_id, req.top_k)

        return SearchResponse(
            results=[SearchResult(**r) for r in results],
            query=req.question,
            project_id=req.project_id,
            count=len(results)
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")


@app.post("/ask", response_model=AskResponse)
def ask_question(req: AskRequest):
    """
    Answer question using RAG (Retrieval-Augmented Generation)

    Flow:
    1. Retrieve top-5 chunks (W3 retriever)
    2. Build prompt with chunks
    3. Call LLM
    4. Parse response
    5. Return answer + sources

    Three response types:
    - Answerable: answer with facts + sources
    - Unanswerable: "I don't have..." + sources=[]
    - Unauthorized: "I cannot..." + sources=[]
    """
    try:
        chunks = search_similar(
            query=req.question,
            project_id=req.project_id,
            top_k=5
        )

        if not chunks:
            return AskResponse(
                answer="I don't have that information in the available documents.",
                sources=[],
                project_id=req.project_id
            )

        user_prompt = build_rag_prompt(req.question, chunks, req.project_id)

        result = generate_rag_answer(
            system_prompt=RAG_SYSTEM_PROMPT,
            user_prompt=user_prompt
        )

        return AskResponse(
            answer=result["answer"],
            sources=result["sources"],
            project_id=req.project_id
        )

    except LLMError as e:
        raise HTTPException(status_code=STATUS[e.kind], detail=f"LLM service error: {e.kind}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal error: {str(e)}")