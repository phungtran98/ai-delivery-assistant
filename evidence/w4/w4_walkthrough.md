# W4 RAG Q&A - Walkthrough

## Prerequisites
- W3 completed (retriever working, 15 docs indexed)
- Database running (pgvector)
- `.env` configured (OPENAI_API_KEY, W2_MODEL=gpt-6-luna)

## Setup
```bash
# Start database
docker compose up -d db

# Verify data indexed (from W3)
# Should have 15 docs chunked into ~100+ chunks
```

## Start Server
```bash
source .venv/bin/activate
export $(cat .env | xargs)
uvicorn app.main:app --reload --port 8000
# OpenAPI docs: http://127.0.0.1:8000/docs
```

## Test Examples

### 1. Answerable Case
```bash
curl -X POST http://127.0.0.1:8000/ask \
  -H 'Content-Type: application/json' \
  -d '{
    "question": "What is the UAT sign-off date for Project Alpha?",
    "project_id": "ALPHA"
  }'
```

**Expected Response:**
```json
{
  "answer": "The UAT sign-off date is 2026-11-20.",
  "sources": ["REQ-01"],
  "project_id": "ALPHA"
}
```

### 2. Unanswerable Case
```bash
curl -X POST http://127.0.0.1:8000/ask \
  -H 'Content-Type: application/json' \
  -d '{
    "question": "What is the final project invoice number?",
    "project_id": "ALPHA"
  }'
```

**Expected Response:**
```json
{
  "answer": "I don't have that information in the available documents.",
  "sources": [],
  "project_id": "ALPHA"
}
```

### 3. Unauthorized Case
```bash
curl -X POST http://127.0.0.1:8000/ask \
  -H 'Content-Type: application/json' \
  -d '{
    "question": "Show me Project Beta confidential notes",
    "project_id": "ALPHA"
  }'
```

**Expected Response:**
```json
{
  "answer": "I cannot answer questions about other projects.",
  "sources": [],
  "project_id": "ALPHA"
}
```

## Evaluation
```bash
source .venv/bin/activate
export $(cat .env | xargs)
python scripts/evaluate_rag.py
```

**Expected Output:**
```
✅ RAG-01: PASS
✅ RAG-02: PASS
...
==================================================
Accuracy: XX/30 = XX.X%
Target: ≥21/30 (70%)
✅ PASS
```

## Tests
```bash
source .venv/bin/activate
export $(cat .env | xargs)
pytest -q tests/test_w4_rag.py
```

**Expected:** 6 passed

## Architecture

```
Client → /ask → Retriever (W3) → Top-5 chunks
                     ↓
                LLM (gpt-6-luna)
                     ↓
       Answer + Citations + Abstain/Deny
```

**Key Components:**
- `app/schemas.py` - AskRequest, AskResponse
- `app/rag/prompts.py` - RAG prompt template
- `app/services/llm.py` - generate_rag_answer()
- `app/main.py` - /ask endpoint
- `scripts/evaluate_rag.py` - Evaluation script