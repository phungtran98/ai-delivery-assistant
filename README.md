# AI Engineering Fast-Track V12 – Member Starter Kit

Companion to `TMA_AI_Engineering_Fast_Track_Member_Package_v12_Self_Learning_Ready.pptx`.
This kit provides **real synthetic fixtures and reusable local tools**; it intentionally does **not** include completed assignment solutions.

## Quick start (macOS / Linux / Windows PowerShell equivalent)
1. Install **Python 3.11+**, Git and Docker; use an isolated training environment.
2. `python -m venv .venv` then activate the environment.
3. `pip install -r requirements.txt`.
4. `python scripts/smoke_test.py` — expected output ends with **PASS**.
5. `pytest -q tests/test_mock_jira.py` — expected **3 passed**.
6. `uvicorn app.mock_jira:app --reload --port 8001`; visit `http://127.0.0.1:8001/docs`.
7. Example read-only call: `curl -H 'X-Allowed-Project: ALPHA' http://127.0.0.1:8001/projects/ALPHA/sprints/12/issues`.
8. For W3, run `docker compose up -d db` and use pgvector. Your implementation should add the ingestion pipeline.

### W0 kickoff
Commands and results: [evidence/w0/w0_kickoff.md](evidence/w0/w0_kickoff.md).

### W1 prompt engineering
- Prompts: [prompts/w1/v1.md](prompts/w1/v1.md), [v2](prompts/w1/v2.md), [v3](prompts/w1/v3.md)
- Predictions: [w1_predictions.csv](evidence/w1/w1_predictions.csv), [v2](evidence/w1/w1_predictions_v2.csv), [v3](evidence/w1/w1_predictions_v3.csv)
- Comparison: [evidence/w1/w1_v1_v2_v3_compare.md](evidence/w1/w1_v1_v2_v3_compare.md)
- Error reasons: [evidence/w1/w1_error_reasons.md](evidence/w1/w1_error_reasons.md)
- Score: `python scripts/evaluate_issue_classifier.py evidence/w1/w1_predictions_v3.csv`

### W2 LLM API & structured output (GATE 1)
Provider: OpenAI. W1 model: `OPENAI_MODEL` (ví dụ `gpt-4.1`). W2 model: `W2_MODEL` (ví dụ `gpt-6-luna`). Cần `OPENAI_API_KEY` và `OPENAI_BASE_URL=https://api.openai.com/v1`.

Chạy API + demo (từ thư mục gốc repo):
```bash
env $(grep -E "^(OPENAI_API_KEY|OPENAI_BASE_URL|W2_MODEL)=" .env | xargs) .venv/bin/uvicorn app.main:app --port 8000
```
- OpenAPI: `http://127.0.0.1:8000/docs`
- Demo UI: `http://127.0.0.1:8000/demo`

Gọi thử:
```bash
curl -s -X POST http://127.0.0.1:8000/analyze-meeting \
  -H 'Content-Type: application/json' \
  -d '{"meeting_text":"Meeting Date: 2026-11-23\nAttendees: Phu, Hung\n\nThe team agreed to prioritize the login bug. Phu will fix authentication by November 25, 2026."}'
```

| Tình huống | HTTP |
|---|---|
| Input rỗng / dưới 20 ký tự | 422 |
| Timeout upstream | 504 |
| Rate limit (429) | 429 |
| Upstream 5xx / lỗi kết nối | 502 |
| JSON sai khuôn sau retry | 502 |

Test và eval:
```bash
.venv/bin/python -m pytest -q tests/test_w2_errors.py tests/test_mock_jira.py
.venv/bin/python scripts/evaluate_w2_meetings.py
```
- Walkthrough: [evidence/w2/w2_walkthrough.md](evidence/w2/w2_walkthrough.md)
- Eval JSON: [evidence/w2/w2_eval.json](evidence/w2/w2_eval.json)
- Error reasons: [evidence/w2/w2_error_reasons.md](evidence/w2/w2_error_reasons.md)
- HTTP examples: [evidence/w2/analyze_meeting.http](evidence/w2/analyze_meeting.http)

### W3 RAG Infrastructure – Semantic Search with pgvector
**Goal**: Build retrieval foundation cho RAG Q&A (W4) - semantic search với project isolation.

**Setup database:**
```bash
# Start PostgreSQL với pgvector extension
docker compose up -d db

# Initialize schema
python app/rag/init_db.py
```

**Ingest documents:**
```bash
# Index 15 documents vào vector DB
python app/rag/ingest.py
# Expected: 15 docs indexed (5 ALPHA + 5 BETA + 5 GAMMA)

# Verify
docker exec -i ai-delivery-assistant-db-1 psql -U training -d aibootcamp -c \
  "SELECT project_id, COUNT(DISTINCT doc_id) as docs FROM document_chunks GROUP BY project_id;"
```

**Run API:**
```bash
uvicorn app.main:app --reload --port 8000
# OpenAPI docs: http://127.0.0.1:8000/docs
```

**Test search:**
```bash
# Search trong project ALPHA
curl -X POST http://127.0.0.1:8000/search \
  -H 'Content-Type: application/json' \
  -H 'X-Allowed-Project: ALPHA' \
  -d '{
    "question": "What is the UAT date for Project Alpha?",
    "project_id": "ALPHA",
    "top_k": 5
  }'

# Expected: 5 results, all có project_id = "ALPHA"
```

**Evaluate Recall@5:**
```bash
python scripts/evaluate_retrieval.py
# Target: ≥16/20 (80%)
# Actual: 20/20 (100%) ✅
```

**Security tests:**
```bash
pytest -q tests/test_w3_security.py
# Expected: 5 passed (cross-project isolation)
```

**Key metrics:**
- **Recall@5**: 100% (20/20 hits) - vượt target 80%
- **Top-1 Accuracy**: 20% (4/20) - relevant doc ở rank 1
- **MRR**: 0.474 - average rank ~2.1
- **Cross-project leaks**: 0

**Architecture:**
```
15 Documents → Chunker (600 tokens) → OpenAI Embeddings (1536 dim)
     ↓
PostgreSQL + pgvector (cosine similarity, ivfflat index)
     ↓
Semantic Search (top-k + SQL project filter)
     ↓
FastAPI /search endpoint
```

**Trade-offs:**
- Embedding: `text-embedding-3-small` (cost/quality balance)
- Chunk: 600 tokens, 100 overlap (docs ngắn → 1 chunk/doc)
- Similarity: Cosine distance (normalized embeddings)
- Index: ivfflat (đủ cho 15 docs)
- Security: SQL WHERE filter (không post-filter)

**Evidence:**
- Walkthrough: [evidence/w3/w3_walkthrough.md](evidence/w3/w3_walkthrough.md)
- Evaluation: [evidence/w3/w3_retrieval_eval.json](evidence/w3/w3_retrieval_eval.json)
- HTML Report: [evidence/w3/w3_evaluation_report.html](evidence/w3/w3_evaluation_report.html) (interactive với rank badges)
- Presentation: [evidence/w3/w3_presentation_slides.html](evidence/w3/w3_presentation_slides.html) (13 slides)
- Demo Script: [evidence/w3/w3_demo_script.md](evidence/w3/w3_demo_script.md)
- HTTP Examples: [evidence/w3/search_examples.http](evidence/w3/search_examples.http)

### Resource map
- `data/documents/`: 15 synthetic documents plus manifest (5 requirements, 5 technical, 5 PM)
- `data/jira/issues.json`: 30 sample issue records for Projects ALPHA/BETA/GAMMA
- `data/evaluation/`: 20 labeled issue cases, 20 retrieval queries, 30 RAG cases, 20 agent scenarios, 10 security cases
- `app/mock_jira.py`: working read-only mock Jira API for W5 onward
- `scripts/evaluate_issue_classifier.py`: scoring harness; supply CSV with headers `issue_id,predicted_category,predicted_priority`
- `evidence/weekly_pr_template.md`: required PR/evidence structure
- `assignments/`: weekly handoff instructions; slide deck contains full requirements and PASS criteria

## Safety and limitations
- **TRAINING FIXTURES ONLY.** Do not copy real customer data into model APIs without written approval.
- Mock authorization via `X-Allowed-Project` is **not suitable for production**. Replace with identity, authentication and server-side authorization in W7.
- LLM responses are nondeterministic; test using consistent model configuration, recorded prompt versions and human-reviewed evaluations.
- Hidden mentor assessment fixtures must remain **separate from this member-facing kit**.
- The `requirements.txt` pins broad compatible release families; AI Lead should lock tested versions before program rollout.
- No company-specific Git URL, API credentials, staging URLs or mentor contacts are invented. AI Lead must fill those in during kickoff.
