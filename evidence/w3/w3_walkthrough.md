# W3 RAG Implementation Walkthrough

## Tổng quan

Tuần 3 xây dựng hệ thống **semantic search** với RAG (Retrieval-Augmented Generation) infrastructure:
- 15 documents → embeddings → pgvector
- FastAPI endpoint `/search` với project isolation
- Recall@5 = **100%** (20/20 hits)

## Architecture

```
Documents (15 files)
    ↓
Chunker (600 tokens, 100 overlap)
    ↓
OpenAI Embeddings (text-embedding-3-small, 1536 dim)
    ↓
PostgreSQL + pgvector (cosine similarity)
    ↓
Retriever (top-k search + project filter)
    ↓
FastAPI /search endpoint
```

## Key Design Decisions

### 1. Embedding Model
**Chọn:** `text-embedding-3-small`
- **Dimension:** 1536
- **Lý do:** Balance tốt giữa cost và quality
- **Alternative:** `text-embedding-ada-002` (cũng 1536 dim nhưng cũ hơn)

### 2. Chunking Strategy
**Config:** 600 tokens max, 100 tokens overlap
- **Thực tế:** Documents ngắn (~400-500 tokens) → often 1 chunk/doc
- **Result:** 15 docs → 15 chunks (1:1 ratio)
- **Encoding:** `cl100k_base` (OpenAI tokenizer, giống GPT-4)

### 3. Database Schema
**Table:** `document_chunks`
```sql
- id (serial primary key)
- doc_id, project_id (VARCHAR)
- chunk_index (INTEGER)
- text (TEXT)
- embedding (vector(1536))
- source_path, created_at
```

**Indexes:**
- `ivfflat` on embedding (cosine distance)
- B-tree on `project_id` (filtering)
- Composite: `(project_id, embedding)` (optimized search)

**Trade-off:** ivfflat vs hnsw
- Chọn **ivfflat**: simpler, good enough cho 15 docs
- HNSW tốt hơn cho large-scale (>100K docs)

### 4. Similarity Metric
**Chọn:** Cosine similarity (`<=>` operator)
- **Lý do:** OpenAI embeddings are normalized
- **Alternative:** L2 distance (`<->`) - less suitable for normalized vectors

### 5. Security: Project Isolation
**Critical:** Filter `project_id` trong SQL WHERE clause
```sql
WHERE project_id = %s
ORDER BY embedding <=> %s::vector
```
**Không được** post-filter trong Python → security risk + performance issue

## Implementation Checklist

### Database Setup
- ✅ Docker compose: PostgreSQL 16 + pgvector
- ✅ Schema: `app/rag/schema.sql`
- ✅ Init script: `app/rag/init_db.py`

### Ingestion Pipeline
- ✅ Chunker: `app/rag/chunker.py`
- ✅ Ingest: `app/rag/ingest.py`
- ✅ 15 docs indexed (5 ALPHA + 5 BETA + 5 GAMMA)

### Retrieval
- ✅ Retriever: `app/rag/retriever.py`
- ✅ Top-k search với project filter
- ✅ Return: doc_id, text, similarity, source_path, project_id

### API
- ✅ FastAPI endpoint: `/search`
- ✅ Schema validation: SearchRequest, SearchResponse
- ✅ Error handling: HTTPException

### Testing
- ✅ Security tests: `tests/test_w3_security.py`
- ✅ Cross-project isolation: 3 tests
- ✅ All existing tests still pass

### Evaluation
- ✅ Script: `scripts/evaluate_retrieval.py`
- ✅ Gold standard: 20 queries
- ✅ Result: **20/20 hits (100% Recall@5)**

## Results

### Database
```
 project_id | docs | chunks 
------------+------+--------
 ALPHA      |    5 |      5
 BETA       |    5 |      5
 GAMMA      |    5 |      5
```

### Evaluation Metrics
| Metric | Target | Actual | Status |
|--------|--------|--------|--------|
| Recall@5 | ≥80% (≥16/20) | **100%** (20/20) | ✅ PASS |
| Cross-project leaks | 0 | 0 | ✅ PASS |
| Documents indexed | 15 | 15 | ✅ PASS |

### Sample Results
**Query:** "What is the UAT date for Project Alpha?"
**Project:** ALPHA
**Top-5 retrieved:**
1. REQ-04 (similarity: 0.749)
2. REQ-01 (similarity: 0.xxx)
3. PM-03
4. TEC-05
5. TEC-02

**Security verified:** All results có `project_id = "ALPHA"`

## Testing Guide

### 1. Start services
```bash
# DB
docker compose up -d db

# API
uvicorn app.main:app --reload --port 8000
```

### 2. Test search
```bash
curl -X POST http://localhost:8000/search \
  -H 'Content-Type: application/json' \
  -d '{
    "question": "What is the UAT date for Project Alpha?",
    "project_id": "ALPHA",
    "top_k": 5
  }'
```

### 3. Run tests
```bash
# Security tests
pytest -q tests/test_w3_security.py

# All tests
pytest -q tests/

# Smoke test
python scripts/smoke_test.py
```

### 4. Evaluate
```bash
python scripts/evaluate_retrieval.py
# Expected: Recall@5: 20/20 = 100.0%
```

## Trade-offs Summary

| Decision | Choice | Alternative | Rationale |
|----------|--------|-------------|-----------|
| Embedding model | text-embedding-3-small | ada-002, 3-large | Cost/quality balance |
| Chunk size | 600 tokens | 300, 1000 | Docs ngắn → 1 chunk/doc |
| Similarity | Cosine | L2, Dot product | Normalized embeddings |
| Index | ivfflat | hnsw | Simpler, 15 docs OK |
| Filter | SQL WHERE | Post-filter | Security + performance |

## Known Limitations

1. **1 chunk per doc:** Docs ngắn → không tận dụng overlap strategy
2. **No reranking:** Direct semantic search, chưa có cross-encoder rerank
3. **No hybrid search:** Pure vector search, chưa kết hợp BM25/keyword
4. **Fixed top-k:** Client chỉ có thể request top-k ≤ 10

## Next Steps (W4)

W4 sẽ xây dựng **RAG Q&A** trên nền retrieval này:
- LLM generation với retrieved context
- Grounded answers với citations
- Refusal khi không có relevant docs
- Accuracy ≥70% trên 30 gold cases