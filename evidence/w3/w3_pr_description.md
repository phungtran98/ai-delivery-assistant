# Weekly Submission – W3 / RAG với pgvector

## Feature (F01 – Document Q&A Foundation)
**W3: RAG Infrastructure** - Semantic search với embeddings + pgvector

## What I studied
1. **Vector databases & similarity search**: pgvector với cosine distance, ivfflat index
2. **Embeddings**: OpenAI text-embedding-3-small, chunking strategy (600 tokens)
3. **Project isolation**: SQL-level filtering để prevent cross-project leaks

## What I built

### Core modules
- `app/rag/schema.sql` - PostgreSQL schema với pgvector extension
- `app/rag/init_db.py` - Database initialization
- `app/rag/chunker.py` - Text chunking (600 tokens, 100 overlap, tiktoken)
- `app/rag/ingest.py` - Document ingestion pipeline (15 docs → embeddings → DB)
- `app/rag/retriever.py` - Semantic search với project filtering
- `app/main.py` - FastAPI endpoint `/search`
- `scripts/evaluate_retrieval.py` - Recall@5 evaluation script
- `tests/test_w3_security.py` - Cross-project isolation tests

### Architecture - Two Separate Flows

**1. INGEST Flow (Offline - run once):**
```
15 Documents (ALPHA/BETA/GAMMA)
    ↓
Read manifest.json + file paths
    ↓
Chunker (600 tokens, 100 overlap, tiktoken)
    ↓
OpenAI Embeddings API (text-embedding-3-small, 1536 dim)
    ↓
INSERT INTO document_chunks (doc_id, project_id, text, embedding, ...)
    ↓
PostgreSQL + pgvector (15 docs stored)
```

**2. RETRIEVE Flow (Online - mỗi request `/search`):**
```
Client: POST /search {question, project_id, top_k}
    ↓
Embed question (cùng model như ingest)
    ↓
SQL Query:
  SELECT ... FROM document_chunks
  WHERE project_id = ? (← SECURITY: filter trước)
  ORDER BY embedding <=> query_vector (← cosine distance)
  LIMIT top_k
    ↓
Return top-k chunks (doc_id, text, similarity, ...)
```

**Key separation:**
- Ingest = **WRITE** to DB (offline, 1 lần)
- Retrieve = **READ** from DB (online, mỗi query)
- Database là bridge giữa 2 flows

## How to run

### Setup
```bash
# Start database
docker compose up -d db

# Initialize schema
python app/rag/init_db.py

# Ingest documents
python app/rag/ingest.py
# Output: 15 docs indexed (5 per project)
```

### Run API
```bash
uvicorn app.main:app --reload --port 8000

# Test search
curl -X POST http://localhost:8000/search \
  -H 'Content-Type: application/json' \
  -d '{
    "question": "What is the UAT date for Project Alpha?",
    "project_id": "ALPHA",
    "top_k": 5
  }'
```

### Run tests
```bash
# Security tests
pytest -q tests/test_w3_security.py
# Output: 5 passed

# W2 tests (regression check)
pytest -q tests/test_mock_jira.py
# Output: 3 passed

# Smoke test
python scripts/smoke_test.py
# Output: PASS
```

### Evaluate
```bash
python scripts/evaluate_retrieval.py
# Output: Recall@5: 20/20 = 100.0% ✅
```

## Results

### Database ingestion
```
 project_id | docs | chunks 
------------+------+--------
 ALPHA      |    5 |      5
 BETA       |    5 |      5
 GAMMA      |    5 |      5
Total: 15 documents indexed
```

### Evaluation metrics
| Metric | Requirement | Actual | Status |
|--------|-------------|--------|--------|
| Recall@5 | ≥16/20 (80%) | **20/20 (100%)** | ✅ PASS |
| Top-1 Accuracy | — | 20% (4/20) | ℹ️ Insight |
| MRR | — | 0.474 | ℹ️ Insight |
| Cross-project leaks | 0 | 0 | ✅ PASS |
| Documents indexed | 15 | 15 | ✅ PASS |
| Security tests | All pass | 5/5 passed | ✅ PASS |

**Perfect recall**: 20/20 queries hit relevant docs trong top-5 (vượt target 80%)

**Additional metrics explained:**
- **Top-1 Accuracy (20%)**: 4/20 queries có relevant doc ở rank 1 → ranking order có thể improve với reranking
- **MRR (0.474)**: Mean Reciprocal Rank ≈ average rank 2.1 → baseline tốt, có thể push to 0.6+ với cross-encoder

### Security validation
- ✅ ALPHA queries chỉ return ALPHA docs
- ✅ BETA queries chỉ return BETA docs
- ✅ GAMMA queries chỉ return GAMMA docs
- ✅ Query chứa tên project khác vẫn không leak (e.g., query "BETA" trong ALPHA context → only ALPHA results)

### Test counts
- **W3 security tests**: 5/5 passed
- **W2 tests (regression)**: 3/3 passed
- **Smoke test**: PASS (15 docs, 30 issues, correct eval counts)

## Known failures / trade-offs

### Design decisions
1. **Embedding model**: text-embedding-3-small
   - **Why**: Good balance cost/quality (~$0.0001/1K tokens)
   - **Alternative**: ada-002 (older), 3-large (expensive)

2. **Chunk size**: 600 tokens, 100 overlap
   - **Result**: Docs ngắn (~400-500 tokens) → often 1 chunk/doc
   - **Trade-off**: Overlap không cần thiết cho docs ngắn, nhưng ready for longer docs

3. **Similarity**: Cosine distance (`<=>`)
   - **Why**: OpenAI embeddings are normalized
   - **Alternative**: L2 (`<->`) less suitable

4. **Index**: ivfflat (lists=100)
   - **Why**: Simple, good for 15 docs
   - **Trade-off**: HNSW tốt hơn cho large-scale (>100K docs)

5. **Security**: SQL WHERE filter
   - **Critical**: Filter project_id trong SQL, không post-filter Python
   - **Why**: Performance + security guarantee

### Limitations
- **1 chunk per doc**: Không tận dụng overlap vì docs quá ngắn
- **No reranking**: Direct semantic search, chưa có cross-encoder
- **No hybrid search**: Pure vector, chưa kết hợp BM25

### Trade-offs accepted
- Simple architecture (no reranking, no hybrid) đủ để đạt 100% Recall@5
- Prioritize correctness + security over optimization

## Evidence files
- `evidence/w3/w3_retrieval_eval.json` - Full evaluation results (20 queries với rank, MRR)
- `evidence/w3/w3_evaluation_report.html` - Interactive HTML report với filters, rank badges
- `evidence/w3/w3_presentation_slides.html` - Full presentation deck (13 slides)
- `evidence/w3/w3_walkthrough.md` - Implementation guide + architecture
- `evidence/w3/w3_presentation_boss.md` - Detailed demo script với metrics explanation
- `evidence/w3/w3_demo_script.md` - 7-minute demo flow với Q&A prep
- `evidence/w3/search_examples.http` - HTTP request examples (8 test cases)
- `scripts/generate_html_report.py` - HTML report generator từ JSON

## Demo link
Local: http://localhost:8000/docs (OpenAPI UI với `/search` endpoint)

## PR link
(Will be filled after creating PR)

## Next action
**W4**: Build RAG Q&A với LLM generation
- Use retriever để fetch context
- Generate grounded answers với citations
- Refuse khi không có relevant info
- Target: ≥70% accuracy trên 30 gold cases