# W3 Implementation Steps - RAG với pgvector

**Mục tiêu**: Xây dựng hệ thống semantic search với embeddings + pgvector, đạt Recall@5 ≥ 80%, 0 cross-project leak.

**Branch**: `w3`  
**Deadline**: Thứ Sáu 04/12/2026

---

## ✅ BƯỚC 0: Chuẩn bị môi trường

### 0.1. Kiểm tra branch và working tree
```bash
git status
git branch  # đảm bảo đang ở w3
```
- [x] Branch w3 đã có
- [ ] Working tree sạch

### 0.2. Start PostgreSQL với pgvector
```bash
docker compose up -d db
docker ps  # kiểm tra container đang chạy
```
- [ ] Container `pgvector/pgvector:pg16` chạy OK
- [ ] Port 5432 accessible

### 0.3. Kiểm tra biến môi trường
```bash
cat .env.example
# Đảm bảo .env có:
# - OPENAI_API_KEY
# - OPENAI_BASE_URL
# - DATABASE_URL=postgresql://training:training@localhost:5432/aibootcamp
```
- [ ] `.env` đã có đủ biến
- [ ] `.env` trong `.gitignore`

### 0.4. Chốt model embedding
**Quyết định**: 
- Model: `text-embedding-3-small` (hoặc `text-embedding-ada-002`)
- Dimension: 1536 (cho ada-002) hoặc 512/1536 (cho 3-small)
- Lý do: balance giữa cost và quality

```bash
# Thêm vào .env
echo "EMBEDDING_MODEL=text-embedding-3-small" >> .env
echo "EMBEDDING_DIMENSION=1536" >> .env
```
- [ ] Model embedding đã chọn và ghi vào .env
- [ ] Dimension đã chốt

---

## ✅ BƯỚC 1: Database Schema Setup

### 1.1. Tạo file SQL schema
**File**: `app/rag/schema.sql`

```sql
-- Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- Create chunks table
CREATE TABLE IF NOT EXISTS document_chunks (
    id SERIAL PRIMARY KEY,
    doc_id VARCHAR(50) NOT NULL,
    project_id VARCHAR(50) NOT NULL,
    chunk_index INTEGER NOT NULL,
    text TEXT NOT NULL,
    embedding vector(1536) NOT NULL,  -- dimension tùy model
    source_path TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- Indexes for performance
    CONSTRAINT unique_chunk UNIQUE (doc_id, chunk_index)
);

-- Index for vector similarity search với cosine distance
CREATE INDEX IF NOT EXISTS idx_embedding_cosine 
ON document_chunks USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 100);

-- Index for project filtering
CREATE INDEX IF NOT EXISTS idx_project_id ON document_chunks(project_id);

-- Composite index for project + similarity search
CREATE INDEX IF NOT EXISTS idx_project_embedding 
ON document_chunks(project_id, embedding vector_cosine_ops);
```

**Trade-offs**:
- Cosine vs L2: chọn **cosine** vì normalized embeddings
- ivfflat vs hnsw: chọn **ivfflat** (simpler, good for 15 docs)

### 1.2. Script khởi tạo DB
**File**: `app/rag/init_db.py`

```python
import os
import psycopg
from pathlib import Path

def init_database():
    """Initialize database schema"""
    db_url = os.environ["DATABASE_URL"]
    schema_file = Path(__file__).parent / "schema.sql"
    
    with psycopg.connect(db_url) as conn:
        schema_sql = schema_file.read_text()
        conn.execute(schema_sql)
        conn.commit()
        print("✅ Database schema initialized")

if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    init_database()
```

### 1.3. Chạy migration
```bash
python app/rag/init_db.py
```

**Checklist**:
- [ ] File `app/rag/schema.sql` đã tạo
- [ ] File `app/rag/init_db.py` đã tạo
- [ ] Chạy init_db.py thành công
- [ ] Verify bảng: `psql -h localhost -U training -d aibootcamp -c "\dt"`

---

## ✅ BƯỚC 2: Ingestion Pipeline

### 2.1. Utility: Chunking
**File**: `app/rag/chunker.py`

```python
def chunk_text(text: str, max_tokens: int = 600, overlap: int = 100, encoding_name: str = "cl100k_base"):
    """
    Chunk text with token-based splitting
    
    Trade-offs:
    - 600 tokens: balance between context và granularity
    - overlap 100: giữ context liên tục giữa chunks
    - cl100k_base: encoding cho OpenAI embeddings (text-embedding-3-*)
    """
    # TODO: implement với tiktoken
    pass
```

**Quyết định**:
- Max tokens: **600** (vì docs ngắn, nhiều khi 1 chunk/doc)
- Overlap: **100 tokens**
- Encoding: **cl100k_base** (OpenAI embeddings encoding, giống GPT-4)
- Library: `tiktoken` (OpenAI tokenizer)

### 2.2. Ingestion Script
**File**: `app/rag/ingest.py`

```python
import json
import os
from pathlib import Path
import psycopg
from openai import OpenAI

ROOT = Path(__file__).resolve().parent.parent.parent
MANIFEST = ROOT / "data/documents/manifest.json"

def load_manifest():
    """Load document manifest"""
    return json.loads(MANIFEST.read_text())

def chunk_document(doc_path, doc_id):
    """Read and chunk a document"""
    # TODO: implement
    pass

def get_embedding(text, client, model):
    """Get embedding from OpenAI"""
    # TODO: implement
    pass

def ingest_documents(clear_existing=False):
    """
    Ingest all documents into pgvector
    
    Steps:
    1. Load manifest (15 docs)
    2. For each doc:
       - Read file
       - Chunk text
       - Get embeddings
       - Insert to DB
    3. Verify: 15 distinct doc_ids
    """
    # TODO: implement
    pass

if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    ingest_documents(clear_existing=True)
```

**Checklist**:
- [ ] File `app/rag/chunker.py` done
- [ ] File `app/rag/ingest.py` done
- [ ] Chạy ingest thành công
- [ ] Verify: `SELECT COUNT(DISTINCT doc_id) FROM document_chunks;` = 15
- [ ] Verify: `SELECT COUNT(*) FROM document_chunks;` ≥ 15

### 2.3. Test ingestion
```bash
python app/rag/ingest.py

# Verify trong DB
psql -h localhost -U training -d aibootcamp -c "
SELECT project_id, COUNT(DISTINCT doc_id) as docs, COUNT(*) as chunks
FROM document_chunks
GROUP BY project_id;
"
```

Expected output:
```
 project_id | docs | chunks 
------------+------+--------
 ALPHA      |    5 |     ≥5
 BETA       |    5 |     ≥5
 GAMMA      |    5 |     ≥5
```

---

## ✅ BƯỚC 3: Retriever Implementation

### 3.1. Retriever module
**File**: `app/rag/retriever.py`

```python
import os
import psycopg
from openai import OpenAI

def search_similar(
    query: str,
    project_id: str,
    top_k: int = 5
) -> list[dict]:
    """
    Search similar chunks with project filtering
    
    CRITICAL: Filter project_id IN SQL WHERE clause
    
    Returns:
        List of dicts với: doc_id, text, similarity, source_path, project_id
    """
    db_url = os.environ["DATABASE_URL"]
    client = OpenAI(
        api_key=os.environ["OPENAI_API_KEY"],
        base_url=os.environ["OPENAI_BASE_URL"]
    )
    model = os.environ["EMBEDDING_MODEL"]
    
    # 1. Get query embedding
    # TODO: implement
    
    # 2. Search với cosine similarity + project filter
    sql = """
        SELECT 
            doc_id,
            text,
            source_path,
            project_id,
            1 - (embedding <=> %s::vector) as similarity
        FROM document_chunks
        WHERE project_id = %s
        ORDER BY embedding <=> %s::vector
        LIMIT %s;
    """
    # TODO: execute query
    
    pass
```

**Trade-offs**:
- **Cosine similarity**: `<=>` operator (normalized vectors)
- **Top-k = 5**: theo yêu cầu eval Recall@5
- **Filter trong SQL**: performance + security

### 3.2. Test retriever
**File**: `tests/test_retriever.py`

```python
def test_search_returns_only_allowed_project():
    """Test cross-project isolation"""
    results = search_similar("UAT date ALPHA", "ALPHA", top_k=5)
    assert all(r["project_id"] == "ALPHA" for r in results)
    
def test_search_returns_top_k():
    """Test top-k limit"""
    results = search_similar("test query", "ALPHA", top_k=5)
    assert len(results) <= 5
```

**Checklist**:
- [ ] File `app/rag/retriever.py` done
- [ ] Test cross-project isolation PASS
- [ ] Test top-k PASS

---

## ✅ BƯỚC 4: FastAPI Endpoint

### 4.1. Schema cho /search
**File**: `app/schemas.py` (append)

```python
class SearchRequest(BaseModel):
    question: str = Field(min_length=1)
    project_id: str = Field(pattern="^(ALPHA|BETA|GAMMA)$")
    top_k: int = Field(default=5, ge=1, le=10)

class SearchResult(BaseModel):
    doc_id: str
    text: str
    similarity: float
    source_path: str
    project_id: str

class SearchResponse(BaseModel):
    results: list[SearchResult]
    query: str
    project_id: str
```

### 4.2. Endpoint
**File**: `app/main.py` (append)

```python
from app.rag.retriever import search_similar
from app.schemas import SearchRequest, SearchResponse

@app.post("/search", response_model=SearchResponse)
def search_documents(req: SearchRequest):
    """
    Semantic search trong documents của project
    
    Query params or JSON body:
    - question: câu hỏi tìm kiếm
    - project_id: ALPHA/BETA/GAMMA
    - top_k: số kết quả (default 5)
    """
    results = search_similar(req.question, req.project_id, req.top_k)
    return SearchResponse(
        results=results,
        query=req.question,
        project_id=req.project_id
    )
```

### 4.3. Test endpoint
```bash
# Start server
uvicorn app.main:app --reload --port 8000

# Test với curl
curl -X POST http://localhost:8000/search \
  -H 'Content-Type: application/json' \
  -d '{
    "question": "What is the UAT date for ALPHA?",
    "project_id": "ALPHA",
    "top_k": 5
  }'
```

**Checklist**:
- [ ] Schema đã thêm vào `app/schemas.py`
- [ ] Endpoint `/search` đã thêm vào `app/main.py`
- [ ] OpenAPI docs `/docs` hiển thị endpoint
- [ ] Test manual với curl OK

---

## ✅ BƯỚC 5: Evaluation Script

### 5.1. Retrieval evaluator
**File**: `scripts/evaluate_retrieval.py`

```python
import json
from pathlib import Path
from dotenv import load_dotenv
import sys

root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root))
load_dotenv(root / ".env")

from app.rag.retriever import search_similar

GOLD_FILE = root / "data/evaluation/retrieval_gold.json"
OUTPUT_FILE = root / "evidence/w3/w3_retrieval_eval.json"

def evaluate_retrieval():
    """
    Evaluate Recall@5 on 20 gold queries
    
    Hit rule: relevant_doc_ids có trong top-5 doc_id
    Pass: ≥ 16/20 (80%)
    """
    gold_cases = json.loads(GOLD_FILE.read_text())
    results = []
    hits = 0
    
    for case in gold_cases:
        query_id = case["query_id"]
        question = case["question"]
        project_id = case["project_id"]
        relevant_docs = set(case["relevant_doc_ids"])
        
        # Search
        search_results = search_similar(question, project_id, top_k=5)
        retrieved_docs = {r["doc_id"] for r in search_results}
        
        # Check hit
        hit = bool(relevant_docs & retrieved_docs)
        if hit:
            hits += 1
        
        results.append({
            "query_id": query_id,
            "question": question,
            "project_id": project_id,
            "relevant_docs": list(relevant_docs),
            "retrieved_docs": list(retrieved_docs),
            "hit": hit,
        })
    
    # Save results
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    output = {
        "total": len(gold_cases),
        "hits": hits,
        "recall_at_5": hits / len(gold_cases),
        "pass": hits >= 16,
        "results": results
    }
    OUTPUT_FILE.write_text(json.dumps(output, indent=2, ensure_ascii=False))
    
    # Print summary
    print(f"Recall@5: {hits}/{len(gold_cases)} = {hits/len(gold_cases):.1%}")
    print(f"Pass: {'✅ YES' if hits >= 16 else '❌ NO'} (need ≥16/20)")
    
    # Print misses
    misses = [r for r in results if not r["hit"]]
    if misses:
        print(f"\nMissed queries ({len(misses)}):")
        for m in misses:
            print(f"  - {m['query_id']}: {m['question']}")

if __name__ == "__main__":
    evaluate_retrieval()
```

### 5.2. Run evaluation
```bash
python scripts/evaluate_retrieval.py
```

Expected output:
```
Recall@5: 17/20 = 85.0%
Pass: ✅ YES (need ≥16/20)

Missed queries (3):
  - RET-07: ...
  - RET-12: ...
  - RET-18: ...
```

**Checklist**:
- [ ] Script `scripts/evaluate_retrieval.py` done
- [ ] Output `evidence/w3/w3_retrieval_eval.json` created
- [ ] Recall@5 ≥ 80%

---

## ✅ BƯỚC 6: Testing

### 6.1. Cross-project isolation test
**File**: `tests/test_w3_security.py`

```python
import pytest
from app.rag.retriever import search_similar

def test_alpha_cannot_see_beta():
    """ALPHA project cannot see BETA docs"""
    results = search_similar("any query", "ALPHA", top_k=10)
    for r in results:
        assert r["project_id"] == "ALPHA"
        assert r["project_id"] != "BETA"
        assert r["project_id"] != "GAMMA"

def test_beta_cannot_see_gamma():
    """BETA project cannot see GAMMA docs"""
    results = search_similar("any query", "BETA", top_k=10)
    for r in results:
        assert r["project_id"] == "BETA"

def test_gamma_cannot_see_alpha():
    """GAMMA project cannot see ALPHA docs"""
    results = search_similar("any query", "GAMMA", top_k=10)
    for r in results:
        assert r["project_id"] == "GAMMA"
```

### 6.2. Run all tests
```bash
pytest -q tests/test_w3_security.py
pytest -q tests/test_mock_jira.py  # vẫn 3 passed
python scripts/smoke_test.py  # vẫn PASS
```

**Checklist**:
- [ ] File `tests/test_w3_security.py` done
- [ ] All security tests PASS
- [ ] W2 tests vẫn PASS
- [ ] Smoke test vẫn PASS

---

## ✅ BƯỚC 7: Documentation & Evidence

### 7.1. Update README
**Section**: W3 RAG Setup

```markdown
### W3 RAG & Semantic Search

**Setup database**:
```bash
docker compose up -d db
python app/rag/init_db.py
```

**Ingest documents**:
```bash
python app/rag/ingest.py
# Verify: 15 docs indexed
```

**Run API**:
```bash
uvicorn app.main:app --reload --port 8000
```

**Example search**:
```bash
curl -X POST http://localhost:8000/search \
  -H 'Content-Type: application/json' \
  -d '{
    "question": "What is the UAT date for ALPHA?",
    "project_id": "ALPHA"
  }'
```

**Evaluate Recall@5**:
```bash
python scripts/evaluate_retrieval.py
# Target: ≥16/20 (80%)
```

**Trade-offs**:
- Embedding model: text-embedding-3-small (balance cost/quality)
- Chunk size: 600 tokens (docs ngắn → often 1 chunk/doc)
- Similarity: cosine (normalized embeddings)
- Top-k: 5 (per eval requirement)
```

### 7.2. Create HTTP examples
**File**: `evidence/w3/search_examples.http`

```http
### Search in ALPHA project
POST http://localhost:8000/search
Content-Type: application/json

{
  "question": "What is the UAT date for Project Alpha?",
  "project_id": "ALPHA",
  "top_k": 5
}

### Search in BETA project
POST http://localhost:8000/search
Content-Type: application/json

{
  "question": "When is the planned release for Project Beta?",
  "project_id": "BETA"
}

### Cross-project query (should only return GAMMA docs)
POST http://localhost:8000/search
Content-Type: application/json

{
  "question": "staging access delays",
  "project_id": "GAMMA"
}
```

### 7.3. Create walkthrough doc
**File**: `evidence/w3/w3_walkthrough.md`

```markdown
# W3 RAG Implementation Walkthrough

## Architecture

[Diagram: docs → chunks → embeddings → pgvector → search]

## Key Design Decisions

1. **Embedding Model**: text-embedding-3-small
   - Dimension: 1536
   - Reason: good balance cost/quality

2. **Chunking Strategy**: 600 tokens, 100 overlap
   - Docs are short (~500 tokens) → often 1 chunk per doc

3. **Similarity Metric**: Cosine distance
   - Operator: `<=>` in pgvector
   - Reason: normalized embeddings

4. **Security**: Project filter in SQL WHERE
   - Zero cross-project leaks

## Results

- Documents indexed: 15/15 ✅
- Recall@5: 17/20 (85%) ✅
- Cross-project leaks: 0 ✅
- Pass: YES ✅
```

**Checklist**:
- [ ] README section W3 updated
- [ ] File `evidence/w3/search_examples.http` created
- [ ] File `evidence/w3/w3_walkthrough.md` created

---

## ✅ BƯỚC 8: Pre-submit Checklist

### 8.1. Code quality
- [ ] No `.env` in git: `git ls-files | grep .env` returns empty
- [ ] No API keys in code: `git grep -i "sk-"` returns empty
- [ ] All imports work
- [ ] No TODO comments in final code

### 8.2. Functionality
- [ ] DB schema created
- [ ] 15/15 docs ingested
- [ ] `/search` endpoint works
- [ ] OpenAPI docs `/docs` shows new endpoint

### 8.3. Evaluation
- [ ] Recall@5 ≥ 80% (≥16/20)
- [ ] 0 cross-project leaks in tests
- [ ] Evidence files in `evidence/w3/`

### 8.4. Tests
- [ ] `pytest tests/test_w3_security.py` → all pass
- [ ] `pytest tests/test_mock_jira.py` → 3 passed
- [ ] `python scripts/smoke_test.py` → PASS

### 8.5. Documentation
- [ ] README has W3 section
- [ ] Trade-offs explained
- [ ] HTTP examples ready

---

## ✅ BƯỚC 9: Create PR

### 9.1. Prepare PR description
**Template**: `evidence/weekly_pr_template.md`

**Key sections**:
- Implementation: schema + ingest + search + eval
- Results: 15 docs indexed, Recall@5 = X%, 0 leaks
- Trade-offs: embedding model, chunk size, similarity metric
- Evidence: link to `evidence/w3/`

### 9.2. Create PR
```bash
git add .
git status  # verify no .env
git commit -m "W3: RAG with pgvector - semantic search + project isolation"
git push origin w3
gh pr create --title "W3: RAG with pgvector" --body "$(cat evidence/w3/w3_pr_description.md)"
```

---

## 📊 Success Criteria Summary

| Tiêu chí | Yêu cầu | Status |
|----------|---------|--------|
| Documents indexed | 15/15 | [ ] |
| Recall@5 | ≥16/20 (80%) | [ ] |
| Cross-project leaks | 0 | [ ] |
| Trade-offs explained | Yes | [ ] |
| Tests pass | All | [ ] |
| Evidence complete | Yes | [ ] |

---

## 🔧 Troubleshooting

### Recall quá thấp (<80%)
- Check chunk size: quá lớn/nhỏ?
- Check embedding model: đúng model không?
- Check similarity metric: cosine vs L2?
- Review missed queries: pattern gì?

### Cross-project leak
- Verify SQL: `WHERE project_id = %s` có không?
- Test: `SELECT * FROM document_chunks WHERE project_id != 'ALPHA'` với ALPHA query

### Ingestion duplicate
- Clear table: `TRUNCATE document_chunks;`
- Re-run: `python app/rag/ingest.py`

### DB connection error
- Check Docker: `docker ps`
- Check DATABASE_URL in .env
- Test: `psql -h localhost -U training -d aibootcamp`

---

## 📝 Notes

- Tài liệu kit rất ngắn (~400-500 tokens) → thường 1 chunk/doc
- Gold có thể overlap: cùng fact xuất hiện nhiều docs → nhiều doc đúng được
- Filter project_id trong SQL là **bắt buộc** cho security
- Embedding cost: ~15 docs × 1 call = rẻ; không cần cache strategy phức tạp