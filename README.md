# AI Engineering Fast-Track V12 – Member Starter Kit

Companion to `TMA_AI_Engineering_Fast_Track_Member_Package_v12_Self_Learning_Ready.pptx`.
This kit provides **real synthetic fixtures and reusable local tools**; it intentionally does **not** include completed assignment solutions.

## Quick start (macOS / Linux / Windows PowerShell equivalent)
1. Install **Python 3.11+**, Git and Docker; use an isolated training environment.
2. `python -m venv .venv` then activate the environment.
3. `pip install -r requirements.txt`.
4. `python scripts/smoke_test.py` — expected output ends with **PASS**.
5. `pytest -q tests/test_mock_jira.py` — expected **3 passed**.
6. `DELIVERY_MODE=local uvicorn app.mock_jira:app --reload --port 8001`; visit `http://127.0.0.1:8001/docs`.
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
DELIVERY_MODE=local .venv/bin/uvicorn app.main:app --env-file .env --port 8000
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
DELIVERY_MODE=local uvicorn app.main:app --env-file .env --reload --port 8000
# OpenAPI docs: http://127.0.0.1:8000/docs
```

**Test search:**
```bash
python -m app.report_auth
ALPHA_ACCESS_TOKEN=$(python -c 'from dotenv import load_dotenv; from app.report_auth import ReportActor, demo_token; load_dotenv(".env"); print(demo_token(ReportActor("ALPHA", "member")))')

# Search trong project ALPHA
curl -X POST http://127.0.0.1:8000/search \
  -H 'Content-Type: application/json' \
  -H "Authorization: Bearer $ALPHA_ACCESS_TOKEN" \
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

### W6 incremental document indexing

Use `streamlit run app/ui/streamlit_app.py` and open **Documents**. Select a project and
document to edit the local source and inspect its indexed chunks. **Save and run ingestion**
updates the selected document and shows how many chunks changed and embeddings were created.
The page needs the existing pgvector schema and the same embedding configuration as W3/W4.

From the terminal, run `python app/rag/ingest.py --doc-id PM-04` to sync one document from disk.
Omit `--doc-id` to check all documents for changes. Use `--clear` for a full rebuild after
changing the embedding model.

### W6 report drafts

For the local W3–W6 exercises, set `DELIVERY_MODE=local` in the ignored `.env`.
Run `python -m app.report_auth` and `python app/rag/init_db.py`, then
start the API with `uvicorn app.main:app --env-file .env --port 8000`.
All **Reports** endpoints use a local demo Bearer token. In Swagger at
`http://127.0.0.1:8000/docs`, use **Authorize** with the ALPHA demo member token.
Generate the token locally and keep it out of evidence and logs.

```bash
python -c 'from dotenv import load_dotenv; from app.report_auth import ReportActor, demo_token; load_dotenv(".env"); print(demo_token(ReportActor("ALPHA", "member")))'
```

`POST /reports` saves a supplied draft and returns its ID with HTTP 201.

```json
{
  "project_id": "ALPHA",
  "sprint_id": 12,
  "period_start": "2026-12-14",
  "period_end": "2026-12-18",
  "content": "Bản nháp mẫu W6. Ngày release dự kiến là 2026-12-03 [REQ-01:0].",
  "sources": ["REQ-01"],
  "evidence": [
    {
      "doc_id": "REQ-01",
      "chunk_index": 0,
      "source_path": "data/documents/REQ-01_alpha_scope_and_acceptance.md",
      "passage": "Planned release: 2026-12-03."
    }
  ]
}
```

`GET /reports/{report_id}` reads the saved draft in the same project's scope.
The response includes the stored `evidence` and `updated_at`. New drafts start with
`updated_at` equal to `created_at`.

To generate a draft from project data, start Mock Jira with
`uvicorn app.mock_jira:app --env-file .env --port 8001` and call `POST /reports/generate` in **Reports**.
For the example below, authorize using the BETA demo member identity.

```json
{
  "project_id": "BETA",
  "sprint_id": 12,
  "period_start": "2026-11-16",
  "period_end": "2026-11-20"
}
```

The generator reads scoped pgvector chunks and sprint issues, calculates sprint metrics,
and saves a draft with its cited `evidence`, `generation_run_id` and `missing_sources`.
Use `GET /reports/{report_id}` to read the draft again with the same demo identity.
Use the run ID to filter the FastAPI log. The report model uses `W6_MODEL` if set,
then `W4_MODEL`, `W2_MODEL` or `OPENAI_MODEL`.

### W6 PM review

Run `python -m app.report_auth` once to configure the local demo identities in the
ignored `.env` file, then run `python app/rag/init_db.py` to add report versions and
review history. Restart FastAPI and Streamlit so both load the same demo key.

Open **Weekly Report** in Streamlit. As **Member**, select a project, generate or
open a saved report, and select **Submit for review**. Switch to **PM** in the
same project, inspect the current version and its evidence, and confirm approval or rejection.
After approval, the PM can use **Send approved report (simulation)** to record a single send for that version.
**Review history** shows the account, version, decision and timestamp.
Use these selectable demo identities in the local training environment.

Run `python scripts/evaluate_w6.py` to index the current fixture documents in a
temporary PostgreSQL schema and replay ten workflow checks and three fault cases.
The conflict case supplies its own two source snippets. Use `--output-dir` to keep
the recorded evidence while checking a new run. See the [W6 evaluation](evidence/w6/W6_EVAL.md)
and [demo walkthrough](evidence/w6/w6_walkthrough.md).

### W7 authenticated MVP

Open the [W7 staging UI](https://ai-delivery-asistant.tigerz2h.click/) and sign in with the demo Member or PM account for the same project. CloudFront serves the React/Vite UI from private S3. The UI uses the same-origin `/api/*` routes and sends the access token from the current session. Staging users and issued access token hashes are stored in PostgreSQL.

Use **Knowledge Q&A** or **Sprint analysis** to explore the project, or open **Weekly reports**. Generate a draft as Member, submit it, then sign in as PM to approve it and record a simulated send. The Jira mock uses read-only sample data.

For a new staging stack, follow the [deployment runbook](evidence/w7/W7_DEPLOY_STEP_BY_STEP.md#2-cấu-hình-secrets-manager) to seed demo users and give FastAPI and Mock Jira the same `W7_JIRA_SERVICE_TOKEN`. `W7_ACCOUNTS_JSON` supports provisioned bearer tokens for API clients. A password-based UI deployment can set it to the string `[]`. Store credentials in Secrets Manager and share demo account details through a private channel.

Use the response header `X-Request-ID` to find the request in CloudWatch and correlate it with the report run or Jira calls. To estimate model spend, set `LLM_INPUT_USD_PER_1M`, `LLM_OUTPUT_USD_PER_1M` and `EMBEDDING_USD_PER_1M` for the deployed models. Jira reads use up to two attempts for transient errors. See the [W7 acceptance checklist](evidence/w7/W7_CHECKLIST.md) and [staging evidence](evidence/w7/W7_STAGING_EVIDENCE.md).

#### W7 container and ECS Fargate release

```bash
docker build -t delivery-w7:local .
bash scripts/smoke_w7_container.sh delivery-w7:local
python -m pytest -q tests/test_w7_security_matrix.py
```

For staging, CloudFront serves the Vite frontend from private S3 and routes `/api/*` through an internal ALB to FastAPI on ECS Fargate. RDS runs PostgreSQL and pgvector. The read-only mock Jira runs on Lambda behind HTTP API Gateway. See the [deployment checklist](evidence/w7/W7_DEPLOY_STEP_BY_STEP.md), [Terraform state setup](evidence/w7/W7_TERRAFORM_REMOTE_STATE.md), and [Singapore cost estimate](evidence/w7/W7_FARGATE_COST.md).

Open a pull request into `w7` to run CI, or push a `w7-v*` tag to build, test and deploy a release. To restore a successful release, run **W7 rollback staging** from the default branch and provide its `release_tag`. The workflow reuses its ECR image and archived Lambda and frontend artifacts. See the [release and rollback runbook](evidence/w7/W7_DEPLOY_STEP_BY_STEP.md#3-phát-hành-và-rollback-qua-github-actions) for environment setup, database checks and verification.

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
- `X-Allowed-Project` is used by the internal mock Jira service. Requests to the Delivery API use Bearer authentication and backend project authorization.
- LLM responses are nondeterministic; test using consistent model configuration, recorded prompt versions and human-reviewed evaluations.
- Hidden mentor assessment fixtures must remain **separate from this member-facing kit**.
- The `requirements.txt` pins broad compatible release families; AI Lead should lock tested versions before program rollout.
- No company-specific Git URL, API credentials, staging URLs or mentor contacts are invented. AI Lead must fill those in during kickoff.
