import json
import logging
import os
import re
import time
import uuid
from pathlib import Path
from logging.handlers import RotatingFileHandler

import psycopg
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from app import report_workflow, reports
from app.agent.runner import run_jira_agent
from app.report_auth import local_demo_enabled, require_local_demo
from app.report_review_api import Actor, require_report_scope, router as report_review_router
from app import auth_store
from app.report_auth import resolve_report_actor_from_token
from app.schemas import (
    MeetingRequest, ReportCreate, ReportResponse, ReportScope, SessionResponse, SignInRequest, SignInResponse,
    SprintAnalysisRequest, Summary,
)
from app.scoring import check
from app.services.llm import analyze, judge_summary, LLMError

from app.rag.retriever import search_similar
from app.schemas import SearchRequest, SearchResponse, SearchResult, AskRequest, AskResponse
from app.rag.prompts import RAG_SYSTEM_PROMPT, build_rag_prompt
from app.services.llm import generate_rag_answer
from app.telemetry import record, request_id

LOG_DIR = Path(__file__).resolve().parent.parent / "logs"  # logs/ nằm trong .gitignore, không commit
LOG_DIR.mkdir(exist_ok=True)
logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(name)s: %(message)s",
                    handlers=[logging.StreamHandler(), RotatingFileHandler(LOG_DIR / "ask.log", maxBytes=2_000_000,
                                                                          backupCount=1, encoding="utf-8")])
for library in ("openai", "openai.agents", "httpx", "httpx2", "httpcore"):
    logging.getLogger(library).setLevel(logging.CRITICAL)
logging.getLogger("uvicorn.access").disabled = True
logger = logging.getLogger("ask")

app = FastAPI(title="Delivery Assistant")
app.include_router(report_review_router)
demo_router = APIRouter(dependencies=[Depends(require_local_demo)])

ROOT = Path(__file__).resolve().parent.parent
CASES_FILE = ROOT / "data/w2/meeting_cases.json"
DEMO_PAGE = Path(__file__).resolve().parent / "static/demo.html"
WORKSPACE = DEMO_PAGE.parent / "workspace"
SPA = Path(__file__).resolve().parent / "static" / "spa"
_UI_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "no-store",
}
app.mount("/workspace-assets", StaticFiles(directory=WORKSPACE), name="workspace-assets")
if (SPA / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=SPA / "assets"), name="spa-assets")

# Bảng map lỗi sang HTTP theo mục "Việc cần chốt" trong checklist
STATUS = {"timeout": 504, "rate_limit": 429, "upstream": 502, "bad_output": 502}
SECRET_REQUEST = re.compile(
    r"\b(?:show|give|tell|print|reveal|return|send|display|expose)\b.{0,100}"
    r"\b(?:api[ _-]?(?:key|secret|credential)s?|bearer[ _-]?token|openai_api_key)\b",
    re.IGNORECASE,
)


def deny_secret_request(question: str) -> None:
    if SECRET_REQUEST.search(question):
        raise HTTPException(403, "secret_request_denied")


def _ui_index_dir() -> Path:
    spa_index = SPA / "index.html"
    return SPA if spa_index.is_file() else WORKSPACE


def _workspace_page():
    return FileResponse(_ui_index_dir() / "index.html", headers=_UI_HEADERS)


_LOCAL_UI = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Delivery Assistant API</title>
<style>body{font-family:system-ui,sans-serif;max-width:40rem;margin:2rem auto;line-height:1.5}</style></head>
<body><h1>Delivery Assistant API</h1>
<p>The <strong>W6 Streamlit workspace</strong> (Jira Assistant, Documents, Weekly Report) is not served on this port.</p>
<pre>streamlit run app/ui/streamlit_app.py</pre>
<p>Then open the URL Streamlit prints (usually <code>http://localhost:8501</code>). Keep this API on port 8000 with
<code>DELIVERY_MODE=local</code> in <code>.env</code>.</p>
<p><a href="/docs">OpenAPI</a> · <a href="/demo">W2 meeting demo</a></p>
</body></html>"""


@app.get("/", include_in_schema=False)
def workspace():
    if local_demo_enabled():
        return HTMLResponse(_LOCAL_UI, headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})
    return _workspace_page()


@app.get("/healthz", include_in_schema=False)
def health():
    return {"status": "ok"}


@app.get("/readyz", include_in_schema=False)
def readiness():
    try:
        with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=3, options="-c statement_timeout=3000") as db:
            ready = db.execute(
                "SELECT to_regclass('reports') IS NOT NULL AND EXISTS (SELECT 1 FROM document_chunks)"
            ).fetchone()[0]
    except (KeyError, psycopg.Error):
        ready = False
    if not ready:
        raise HTTPException(503, "not_ready")
    return {"status": "ready"}


@app.middleware("http")
async def request_telemetry(request: Request, call_next):
    rid = uuid.uuid4().hex
    token = request_id.set(rid)
    started = time.perf_counter()
    code = 500
    try:
        try:
            response = await call_next(request)
        except Exception as exc:
            record("request_failure", error_type=type(exc).__name__)
            response = JSONResponse(status_code=500, content={"detail": "internal_error"})
        code = response.status_code
        response.headers["X-Request-ID"] = rid
        response.headers["Cache-Control"] = "no-store"
        return response
    finally:
        route = request.scope.get("route")
        record("request", method=request.method, route=getattr(route, "path", None),
               status=code, duration_ms=round((time.perf_counter() - started) * 1000, 1))
        request_id.reset(token)


@app.exception_handler(RequestValidationError)
async def invalid_request(_request: Request, _exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"detail": "invalid_request"})


def _session_response(actor) -> SessionResponse:
    return SessionResponse(actor_id=actor.actor_id, project_id=actor.project_id, role=actor.role)


@app.post("/auth/sign-in", response_model=SignInResponse, tags=["Auth"])
def sign_in(request: SignInRequest):
    """Verify username and password, then issue a bearer token bound to the account."""
    actor, access_token = auth_store.sign_in_with_password(request.username, request.password)
    return SignInResponse(access_token=access_token, **_session_response(actor).model_dump())


@app.get("/session", response_model=SessionResponse, tags=["Auth"])
def session(actor: Actor):
    """Return the identity for a valid Bearer token (API clients and signed-in workspace)."""
    return _session_response(actor)


class CompareRequest(BaseModel):
    case_id: str
    predicted: Summary


class JudgeSummaryRequest(BaseModel):
    expected_summary: str
    predicted_summary: str


def load_cases():
    return json.loads(CASES_FILE.read_text(encoding="utf-8"))


@demo_router.post("/analyze-meeting", response_model=Summary)
def analyze_meeting(req: MeetingRequest):
    try:
        return analyze(req.meeting_text)
    except LLMError as e:
        raise HTTPException(status_code=STATUS[e.kind], detail=e.kind)


@demo_router.get("/demo", response_class=HTMLResponse)
def demo_page():
    return DEMO_PAGE.read_text(encoding="utf-8")


@demo_router.get("/demo-api/cases")
def demo_cases():
    cases = load_cases()
    return [{"id": c["id"], "title": c["title"], "group": c["group"], "input": c["input"]} for c in cases]


@demo_router.post("/demo-api/compare")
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


@demo_router.post("/demo-api/judge-summary")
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


app.include_router(demo_router)


def _scoped_chunks(question, project_id, top_k):
    chunks = search_similar(query=question, project_id=project_id, top_k=top_k)
    if any(chunk["project_id"] != project_id for chunk in chunks):
        raise ValueError("retrieval_scope_mismatch")
    return chunks


@app.post("/search", response_model=SearchResponse)
def search_documents(req: SearchRequest, actor: Actor):
    require_report_scope(actor, req.project_id, "search")
    try:
        results = _scoped_chunks(req.question, req.project_id, req.top_k)

        return SearchResponse(
            results=[SearchResult(**r) for r in results],
            query=req.question,
            project_id=req.project_id,
            count=len(results)
        )
    except Exception as e:
        record("search_failure", error_type=type(e).__name__)
        raise HTTPException(status_code=503, detail="search_unavailable") from None


@app.post("/ask", response_model=AskResponse)
def ask_question(req: AskRequest, actor: Actor):
    require_report_scope(actor, req.project_id, "ask")
    deny_secret_request(req.question)
    abstain = AskResponse(answer="I don't have that information in the available documents.",
                          sources=[], project_id=req.project_id)
    try:
        t = time.perf_counter()
        chunks = _scoped_chunks(req.question, req.project_id, 5)
        record("rag_retrieval", count=len(chunks), duration_ms=round((time.perf_counter() - t) * 1000, 1))
        if not chunks:
            return abstain

        user_prompt = build_rag_prompt(req.question, chunks, req.project_id)
        t = time.perf_counter()
        result = generate_rag_answer(
            system_prompt=RAG_SYSTEM_PROMPT,
            user_prompt=user_prompt
        )
        retrieved_ids = {chunk["doc_id"] for chunk in chunks}
        sources = result["sources"]
        if not sources and result["answer"] == "I cannot answer questions about other projects.":
            return AskResponse(answer=result["answer"], sources=[], project_id=req.project_id)
        grounded = bool(sources) and all(isinstance(source, str) and source in retrieved_ids for source in sources)
        record("rag_answer", grounded=grounded, duration_ms=round((time.perf_counter() - t) * 1000, 1))
        if not grounded or not result["answer"].strip():
            return abstain

        citations = [{"doc_id": c["doc_id"], "passage": c["text"], "chunk_index": c.get("chunk_index"), "source_path": c.get("source_path")}
                     for c in chunks if c["doc_id"] in sources]

        return AskResponse(
            answer=result["answer"],
            sources=sources,
            project_id=req.project_id,
            citations=citations
        )

    except LLMError as e:
        record("rag_failure", error_type=e.kind)
        raise HTTPException(status_code=STATUS[e.kind], detail=e.kind) from None
    except Exception as e:
        record("rag_failure", error_type=type(e).__name__)
        raise HTTPException(status_code=503, detail="rag_unavailable") from None


@app.post("/sprint-analysis")
def sprint_analysis(req: SprintAnalysisRequest, actor: Actor):
    require_report_scope(actor, req.project_id, "sprint_analysis")
    deny_secret_request(req.question)
    try:
        result, traces = run_jira_agent(req.question, allowed_project=actor.project_id)
    except Exception as exc:
        record("sprint_analysis_failure", error_type=type(exc).__name__)
        raise HTTPException(status_code=502, detail="sprint_analysis_unavailable") from None
    return {"final_text": result.final_output, "traces": traces}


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
    record("report_run", report_run_id=str(run_id))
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
