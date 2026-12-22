import json
import logging
import os
import time
import uuid
from pathlib import Path

import psycopg
from fastapi import FastAPI, HTTPException, Header, Query, status
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from app import report_workflow, reports
from app.report_review_api import Actor, require_report_scope, router as report_review_router
from app.schemas import MeetingRequest, ReportCreate, ReportResponse, ReportScope, Summary
from app.scoring import check
from app.services.llm import analyze, judge_summary, LLMError

from app.rag.retriever import search_similar
from app.schemas import SearchRequest, SearchResponse, SearchResult, AskRequest, AskResponse
from app.rag.prompts import RAG_SYSTEM_PROMPT, build_rag_prompt
from app.services.llm import generate_rag_answer

# Log để debug /ask: LOG_LEVEL=INFO (mặc định) xem từng bước; LOG_LEVEL=DEBUG xem thêm prompt đầy đủ
LOG_DIR = Path(__file__).resolve().parent.parent / "logs"  # logs/ nằm trong .gitignore, không commit
LOG_DIR.mkdir(exist_ok=True)
logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(name)s: %(message)s",
                    handlers=[logging.StreamHandler(), logging.FileHandler(LOG_DIR / "ask.log", encoding="utf-8")])
logger = logging.getLogger("ask")

app = FastAPI(title="Delivery Assistant W2")
app.include_router(report_review_router)

ROOT = Path(__file__).resolve().parent.parent
CASES_FILE = ROOT / "data/w2/meeting_cases.json"
DEMO_PAGE = Path(__file__).resolve().parent / "static/demo.html"

# Bảng map lỗi sang HTTP theo mục "Việc cần chốt" trong checklist
STATUS = {"timeout": 504, "rate_limit": 429, "upstream": 502, "bad_output": 502}


def require_project_access(x_allowed_project: str | None, project_id: str, tag: str):
    """Kiểm tra quyền dự án TRƯỚC khi retrieve/gọi LLM (teaching mock giống mock_jira: header phải khớp project_id).
    Header do client tự điền nên chưa phải xác thực thật (W7 thay bằng bearer token)."""
    if x_allowed_project != project_id:
        logger.warning("[%s] 403 X-Allowed-Project=%r không khớp project_id=%s", tag, x_allowed_project, project_id)
        raise HTTPException(status_code=403, detail="forbidden_project")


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
def search_documents(req: SearchRequest, x_allowed_project: str | None = Header(default=None)):
    """
    Semantic search trong documents của project

    - **question**: Câu hỏi tìm kiếm
    - **project_id**: ALPHA, BETA, hoặc GAMMA
    - **top_k**: Số kết quả trả về (default 5, max 10)

    Returns:
        Top-K chunks có similarity cao nhất, chỉ từ project được chỉ định

    Security:
        Header X-Allowed-Project phải khớp project_id (403 nếu không), rồi
        filter project_id trong SQL WHERE clause để đảm bảo không leak cross-project
    """
    require_project_access(x_allowed_project, req.project_id, "search")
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
def ask_question(req: AskRequest, x_allowed_project: str | None = Header(default=None)):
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
    rid = uuid.uuid4().hex[:8]  # id chung cho mọi dòng log của 1 request
    t0 = time.perf_counter()
    logger.info("[%s] [1] ask project=%s question=%r", rid, req.project_id, req.question)
    require_project_access(x_allowed_project, req.project_id, rid)  # 403 trước khi retrieve/gọi LLM
    try:
        t = time.perf_counter()
        chunks = search_similar(
            query=req.question,
            project_id=req.project_id,
            top_k=5
        )
        logger.info("[%s] [2] retrieved n=%d ms=%.0f docs=%s", rid, len(chunks), (time.perf_counter() - t) * 1000,
                    [f"{c['doc_id']}:{c['similarity']:.3f}" for c in chunks])

        if not chunks:
            logger.warning("[%s] [2] no chunks for project=%s -> abstain (DB rỗng hoặc chưa ingest?)", rid, req.project_id)
            return AskResponse(
                answer="I don't have that information in the available documents.",
                sources=[],
                project_id=req.project_id
            )

        user_prompt = build_rag_prompt(req.question, chunks, req.project_id)
        logger.info("[%s] [3] prompt chars=%d", rid, len(user_prompt))
        logger.debug("[%s] [3] prompt:\n%s", rid, user_prompt)

        t = time.perf_counter()
        result = generate_rag_answer(
            system_prompt=RAG_SYSTEM_PROMPT,
            user_prompt=user_prompt
        )
        logger.info("[%s] [4] llm ms=%.0f sources=%s answer=%r", rid, (time.perf_counter() - t) * 1000,
                    result["sources"], result["answer"][:200])

        retrieved_ids = [c["doc_id"] for c in chunks]
        stray = [s for s in result["sources"] if s not in retrieved_ids]
        if stray:
            logger.warning("[%s] [4] sources không nằm trong chunk đã truy xuất: %s", rid, stray)

        # Đoạn nguyên văn lấy từ chunk đã truy xuất (không phải do LLM viết); nguồn LLM bịa sẽ không có đoạn nào
        citations = [{"doc_id": c["doc_id"], "passage": c["text"], "chunk_index": c.get("chunk_index"), "source_path": c.get("source_path")}
                     for c in chunks if c["doc_id"] in result["sources"]]

        logger.info("[%s] [5] done citations=%d total_ms=%.0f", rid, len(citations), (time.perf_counter() - t0) * 1000)
        return AskResponse(
            answer=result["answer"],
            sources=result["sources"],
            project_id=req.project_id,
            citations=citations
        )

    except LLMError as e:
        logger.warning("[%s] LLMError kind=%s total_ms=%.0f", rid, e.kind, (time.perf_counter() - t0) * 1000)
        raise HTTPException(status_code=STATUS[e.kind], detail=f"LLM service error: {e.kind}")
    except Exception as e:
        logger.exception("[%s] unexpected error", rid)
        raise HTTPException(status_code=500, detail=f"Internal error: {str(e)}")


@app.post("/reports", response_model=ReportResponse, status_code=status.HTTP_201_CREATED, tags=["Reports"])
def create_report(request: ReportCreate, actor: Actor):
    """Save a weekly report draft supplied by the client."""
    require_report_scope(actor, request.project_id, "create")
    try:
        return reports.save_draft(request, actor_id=actor.actor_id)
    except (psycopg.Error, KeyError) as exc:
        logger.error("reports.create storage error: %s", type(exc).__name__)
        raise HTTPException(status_code=503, detail="report_storage_unavailable") from exc


@app.post("/reports/generate", response_model=ReportResponse, status_code=status.HTTP_201_CREATED, tags=["Reports"])
def generate_report(request: ReportScope, actor: Actor):
    """Generate and save a weekly draft from project documents and sprint issues."""
    require_report_scope(actor, request.project_id, "generate")
    return _generate_report(actor, scope=request)


@app.post("/reports/{report_id}/regenerate", response_model=ReportResponse, tags=["Reports"])
def regenerate_report(report_id: uuid.UUID, actor: Actor, version: int = Query(ge=1)):
    """Refresh the sources and save a draft revision of an existing report."""
    return _generate_report(actor, report_id=report_id, version=version)


def _generate_report(actor, *, scope=None, report_id=None, version=None):
    run_id = uuid.uuid4()
    try:
        if report_id is None:
            return report_workflow.generate_draft(scope, run_id, actor_id=actor.actor_id)
        current = reports.find_report(report_id, actor.project_id)
        if current is None:
            raise reports.ReportNotFound()
        if current.version != version:
            raise reports.ReportConflict("report_version_changed")
        scope = ReportScope(
            project_id=current.project_id, sprint_id=current.sprint_id,
            period_start=current.period_start, period_end=current.period_end,
        )
        return report_workflow.generate_draft(scope, run_id, actor_id=actor.actor_id, current=current)
    except reports.ReportNotFound as exc:
        raise HTTPException(status_code=404, detail="report_not_found") from exc
    except reports.ReportConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except report_workflow.ReportSourcesUnavailable as exc:
        error = "report_refresh_sources_incomplete" if report_id is not None else "report_sources_unavailable"
        raise HTTPException(status_code=503, detail={"error": error, "run_id": str(run_id)}) from exc
    except LLMError as exc:
        raise HTTPException(status_code=STATUS[exc.kind], detail={"error": exc.kind, "run_id": str(run_id)}) from exc
    except (psycopg.Error, KeyError) as exc:
        logger.error("report_run=%s step=save_draft outcome=error type=%s", run_id, type(exc).__name__)
        raise HTTPException(status_code=503, detail={"error": "report_storage_unavailable", "run_id": str(run_id)}) from exc


@app.get("/reports/{report_id}", response_model=ReportResponse, tags=["Reports"])
def get_report(report_id: uuid.UUID, actor: Actor):
    """Read a saved report in the current project's scope."""
    try:
        report = reports.find_report(report_id, actor.project_id)
    except (psycopg.Error, KeyError) as exc:
        logger.error("reports.read storage error: %s", type(exc).__name__)
        raise HTTPException(status_code=503, detail="report_storage_unavailable") from exc
    if report is None:
        raise HTTPException(status_code=404, detail="report_not_found")
    return report
