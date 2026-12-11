# W3 Mentor Review Questions - Expected Q&A

**Role**: AI Lead/Mentor reviewing W3 RAG Infrastructure submission  
**Goal**: Test understanding, implementation quality, và trade-off reasoning

---

## 📋 Categories

1. [Conceptual Understanding](#1-conceptual-understanding) - Hiểu concept cơ bản
2. [Implementation Details](#2-implementation-details) - Chi tiết technical
3. [Design Decisions & Trade-offs](#3-design-decisions--trade-offs) - Lý do design
4. [Security & Edge Cases](#4-security--edge-cases) - Security và edge cases
5. [Metrics & Evaluation](#5-metrics--evaluation) - Hiểu metrics
6. [Scalability & Future](#6-scalability--future) - Thinking ahead
7. [Alternative Approaches](#7-alternative-approaches) - So sánh options

---

## 1. Conceptual Understanding

### Q1.1: "Giải thích RAG là gì? Tại sao cần retrieval?"

**Expected Answer:**
> "RAG = Retrieval-Augmented Generation. Thay vì nhét toàn bộ docs vào LLM context (expensive + limited window), em retrieve top-k relevant chunks trước, rồi mới pass vào LLM.
> 
> Benefits:
> - Cost efficiency: Chỉ embed 1 lần, search rẻ
> - Longer corpus: Support >100K docs, không giới hạn bởi context window
> - Up-to-date: Update DB mà không retrain model"

**Why ask:** Test hiểu big picture, không chỉ implement mù quáng

**Red flags:**
- ❌ "RAG là retrieve docs" (quá vague)
- ❌ Không biết tại sao không nhét toàn bộ vào LLM

---

### Q1.2: "Phân biệt 2 luồng INGEST và RETRIEVE?"

**Expected Answer:**
> "2 luồng riêng biệt:
> 
> **INGEST (offline, chạy 1 lần):**
> - Docs → Chunk → Embed → INSERT DB
> - WRITE operation
> - Cost: 15 docs × embedding API
> 
> **RETRIEVE (online, mỗi query):**
> - Query → Embed → SQL SELECT → Return
> - READ operation
> - Cost: 1 query × embedding API
> 
> Key: API `/search` KHÔNG ingest lại docs. DB là bridge giữa 2 flows."

**Why ask:** Rất nhiều người confused về khi nào ingest

**Red flags:**
- ❌ "API search sẽ re-embed documents" (sai rồi!)
- ❌ Không phân biệt được offline vs online

---

### Q1.3: "Embedding là gì? Vector 1536 chiều nghĩa là sao?"

**Expected Answer:**
> "Embedding = biến text thành vector số. Model `text-embedding-3-small` trả về 1536 numbers.
> 
> Ví dụ:
> - 'UAT date' → [0.012, -0.034, 0.156, ...]
> - 'release date' → [0.015, -0.031, 0.160, ...] (gần nghĩa → vector gần nhau)
> 
> 1536 dimensions = 1536 features/aspects mà model học được. Càng nhiều dim → càng nuanced nhưng cost storage cao hơn."

**Why ask:** Foundation concept, phải hiểu rõ

**Red flags:**
- ❌ "Embedding là encrypt text" (sai khái niệm)
- ❌ Không biết tại sao cần vector

---

## 2. Implementation Details

### Q2.1: "Tại sao dùng Cosine distance, không phải L2?"

**Expected Answer:**
> "OpenAI embeddings are **normalized** (magnitude = 1).
> 
> Với normalized vectors:
> - **Cosine distance** (`<=>`) optimal → đo góc, không care magnitude
> - **L2 distance** (`<->`) sub-optimal → đo khoảng cách tuyệt đối
> 
> Nếu dùng L2 trên normalized vectors → kết quả giống cosine nhưng computation phức tạp hơn không cần thiết."

**Why ask:** Test hiểu khi nào dùng metric nào

**Red flags:**
- ❌ "Nghe docs nói dùng cosine nên dùng" (không hiểu lý do)
- ❌ "L2 và cosine giống nhau" (sai)

---

### Q2.2: "Chunk size 600 tokens - tại sao chọn con số này?"

**Expected Answer:**
> "Trade-off giữa context và granularity:
> 
> **Chọn 600 vì:**
> - Docs training kit ngắn (~400-500 tokens) → 600 đủ cover 1 doc
> - Nếu 300: Docs dài bị split nhiều → mất context
> - Nếu 1000: Quá lớn → nhiễu nhiều, similarity kém
> 
> **Thực tế:** Docs ngắn nên 1 doc = 1 chunk. Nhưng architecture ready cho docs dài hơn sau này."

**Why ask:** Test có suy nghĩ về trade-offs hay chỉ copy config

**Red flags:**
- ❌ "Copy từ tutorial" (không justify)
- ❌ "600 là best practice" (không có universal best)

---

### Q2.3: "Index ivfflat vs HNSW - tại sao chọn ivfflat?"

**Expected Answer:**
> "**ivfflat:**
> - Simpler implementation
> - Good cho small-medium corpus (<10K docs)
> - Build index fast
> - Em có 15 docs → ivfflat đủ
> 
> **HNSW:**
> - Better recall & speed cho large corpus (>100K)
> - Complex, slower build time
> - Overkill cho 15 docs
> 
> Decision: ivfflat đủ cho W3. Nếu scale to 10K+ docs thì consider HNSW."

**Why ask:** Test hiểu khi nào optimize, khi nào keep simple

**Red flags:**
- ❌ "ivfflat tốt hơn HNSW" (không có absolute better)
- ❌ Không biết HNSW là gì

---

### Q2.4: "Overlap 100 tokens - có dùng được không với docs ngắn?"

**Expected Answer:**
> "**Thực tế:** Không dùng được vì docs < chunk size (400 < 600).
> 
> 1 doc ngắn → 1 chunk → không có overlap.
> 
> **Nhưng OK vì:**
> - Architecture ready cho longer docs
> - Overlap strategy đúng (100/600 ≈ 16% là reasonable)
> - Không làm hại performance
> 
> **If asked to remove:** Có thể, nhưng keep vì future-proof."

**Why ask:** Test có aware implementation reality hay chỉ follow plan

**Red flags:**
- ❌ "Overlap giúp cải thiện recall của em" (sai - không dùng được)
- ❌ Không nhận ra 1 doc = 1 chunk

---

## 3. Design Decisions & Trade-offs

### Q3.1: "Tại sao dùng OpenAI embedding, không dùng open-source (sentence-transformers)?"

**Expected Answer:**
> "Trade-off: cost vs convenience vs quality
> 
> **OpenAI:**
> - ✅ Better quality (sota model)
> - ✅ No infra overhead (no GPU needed)
> - ✅ Fast to implement
> - ❌ Cost per call (~$0.0001/1K tokens)
> - Cost 15 docs: $0.0002 → negligible
> 
> **Open-source:**
> - ✅ Free inference
> - ❌ Need GPU/setup
> - ❌ Slower development
> - ❌ Quality có thể lower
> 
> Decision: OpenAI vì training project, cost negligible, focus on learning RAG concepts."

**Why ask:** Test business thinking, không chỉ technical

**Red flags:**
- ❌ "OpenAI luôn tốt hơn" (không có always better)
- ❌ Không tính cost (~$0.0002 cho 15 docs)

---

### Q3.2: "Top-k = 5 - tại sao không 3 hay 10?"

**Expected Answer:**
> "**Top-5 vì:**
> - Eval metric là Recall@5 → phải test với 5
> - Balance: 3 quá ít (miss context), 10 quá nhiều (noise cho LLM)
> - Standard practice trong IR research
> 
> **W4 RAG:** LLM sẽ đọc top-5. Với ~400 tokens/chunk × 5 = 2K tokens context → reasonable cho LLM.
> 
> **Có thể adjust:** Client có thể request top_k 1-10 via API param."

**Why ask:** Test hiểu relationship giữa retrieval và downstream usage

**Red flags:**
- ❌ "5 là magic number" (phải explain why)
- ❌ Không nghĩ về W4 LLM context limit

---

### Q3.3: "Nếu lead yêu cầu reduce cost - làm sao?"

**Expected Answer:**
> "**Cost breakdown:**
> - Ingest: 15 docs × 500 tokens = 7.5K tokens → $0.00015
> - Query: 1 query × 20 tokens → $0.0000004
> 
> **Options giảm cost:**
> 1. Switch to open-source embeddings (free) - but need GPU
> 2. Cache query embeddings (nếu repeated queries) - minor gain
> 3. Reduce embedding dim (3-small có dimension options) - trade quality
> 
> **Recommendation:** Không nên optimize vì:
> - Current cost: ~$0.0002 for 15 docs
> - Optimization effort > cost saving
> - Focus on W4 features instead"

**Why ask:** Test pragmatic thinking - khi nào optimize, khi nào không

**Red flags:**
- ❌ Không biết cost breakdown
- ❌ Suggest premature optimization

---

## 4. Security & Edge Cases

### Q4.1: "Giải thích cách prevent cross-project leak. Tại sao filter trong SQL?"

**Expected Answer:**
> "**Security implementation:**
> ```sql
> SELECT ... FROM document_chunks
> WHERE project_id = %s  -- ← Filter TRƯỚC khi search
> ORDER BY embedding <=> query_vector
> LIMIT 5
> ```
> 
> **Tại sao trong SQL:**
> - ✅ Filter trước vector search → không bao giờ touch data của project khác
> - ✅ Performance: Narrow search space
> - ✅ Guarantee: DB enforces, không dựa vào Python logic
> 
> **Nếu post-filter Python:**
> - ❌ Lấy top-5 global → có thể leak trong memory/logs
> - ❌ Security risk: Bug trong Python code có thể expose
> - ❌ Performance: Search toàn bộ DB rồi mới filter"

**Why ask:** Critical security understanding

**Red flags:**
- ❌ "Filter sau khi lấy kết quả" (security hole!)
- ❌ Không hiểu SQL vs Python filtering difference

---

### Q4.2: "Query về BETA nhưng trong ALPHA context - sao xử lý?"

**Expected Answer:**
> "Test case có trong security tests:
> 
> ```python
> query = 'What is UAT date for Project Beta?'
> project_id = 'ALPHA'  # User chỉ được phép ALPHA
> ```
> 
> **Result:**
> - SQL: `WHERE project_id = 'ALPHA'`
> - Chỉ search trong ALPHA docs
> - Trả về ALPHA docs có similarity cao (có thể không relevant với Beta)
> - **Zero BETA docs leaked**
> 
> **Semantic search không care keyword 'Beta' trong query** - chỉ care vector similarity trong allowed project."

**Why ask:** Test hiểu semantic search vs keyword search

**Red flags:**
- ❌ "Query có chữ BETA nên sẽ leak BETA docs" (sai!)
- ❌ Không test case này

---

### Q4.3: "Nếu user gửi project_id = 'ALPHA; DROP TABLE' - có SQL injection không?"

**Expected Answer:**
> "**Không có SQL injection vì:**
> 
> 1. **Pydantic validation:**
> ```python
> project_id: str = Field(pattern="^(ALPHA|BETA|GAMMA)$")
> ```
> → Reject trước khi vào SQL
> 
> 2. **Parameterized query:**
> ```python
> cur.execute(sql, (embedding, project_id, embedding, top_k))
> ```
> → psycopg escape params
> 
> 3. **Defense in depth:**
> - API validation layer
> - SQL param binding
> - DB least privilege (read-only user nếu production)
> 
> **Test:** Gửi malicious input → 422 Validation Error, không reach DB."

**Why ask:** Basic security awareness

**Red flags:**
- ❌ "SQL injection có thể xảy ra" (nếu không có validation)
- ❌ Không biết parameterized query là gì

---

### Q4.4: "Database down - API trả về gì?"

**Expected Answer:**
> "**Current behavior:** 500 Internal Server Error
> 
> ```python
> except Exception as e:
>     raise HTTPException(status_code=500, detail=f'Search failed: {str(e)}')
> ```
> 
> **Trade-off:**
> - ✅ Simple error handling
> - ❌ Không distinguish DB down vs query error
> 
> **Better approach (W5+):**
> - Catch `psycopg.OperationalError` → 503 Service Unavailable
> - Catch `ValueError` (bad input) → 400 Bad Request
> - Catch generic → 500
> - Log error details for monitoring"

**Why ask:** Test error handling thinking

**Red flags:**
- ❌ "API sẽ crash" (không, có exception handling)
- ❌ Không nghĩ về distinguish error types

---

## 5. Metrics & Evaluation

### Q5.1: "Recall@5 = 100% - quá tốt, có đáng ngờ không?"

**Expected Answer:**
> "**Không đáng ngờ vì:**
> 
> 1. **Corpus nhỏ (15 docs):**
>    - Mỗi project 5 docs
>    - Embeddings rất distinct
>    - Hard to miss relevant doc trong 5/5 docs
> 
> 2. **Gold queries designed well:**
>    - Queries rõ ràng, specific
>    - Không phải adversarial cases
>    - Test fundamental retrieval
> 
> 3. **Semantic search strong:**
>    - OpenAI embeddings good quality
>    - Cosine similarity effective
> 
> **Expect với larger corpus:** Recall sẽ giảm xuống ~85-90%, vẫn trên target 80%."

**Why ask:** Test critical thinking - kết quả quá tốt có thể indicate issue

**Red flags:**
- ❌ "100% là perfect, không cần suy nghĩ gì" (thiếu critical thinking)
- ❌ Không anticipate recall sẽ giảm khi scale

---

### Q5.2: "Top-1 Accuracy = 20% - thấp quá, có vấn đề không?"

**Expected Answer:**
> "**Không phải vấn đề lớn vì:**
> 
> 1. **Recall@5 = 100%:**
>    - Relevant doc vẫn trong top-5
>    - Chỉ không phải vị trí #1
> 
> 2. **W4 RAG đọc cả top-5:**
>    - LLM sẽ xem 5 chunks
>    - Rank 2-5 vẫn useful
>    - Không depend vào rank 1
> 
> 3. **Có thể improve:**
>    - Reranking (cross-encoder) → push to 40-50%
>    - Hybrid search (BM25 + vector) → better rank 1
>    - Nhưng không urgent cho W3
> 
> **Trade-off:** Accept 20% vì effort to improve > benefit ở scale này."

**Why ask:** Test hiểu khi nào metric thấp là OK

**Red flags:**
- ❌ "20% là failed" (không phải, context matters)
- ❌ Panic và muốn rewrite everything

---

### Q5.3: "MRR = 0.474 nghĩa là gì? Tốt hay xấu?"

**Expected Answer:**
> "**MRR = Mean Reciprocal Rank:**
> - 0.474 = average 1/rank ≈ 1/2.1
> - Nghĩa là relevant doc average ở **vị trí thứ 2**
> 
> **Benchmark:**
> - 0.4-0.6: Acceptable (← chúng ta)
> - 0.6-0.8: Good
> - 0.8-1.0: Excellent
> 
> **Context:**
> - Baseline system: 0.474 là reasonable
> - Có thể improve to 0.6-0.7 với reranking
> - Nhưng không critical cho W3/W4
> 
> **Why matter:** Rank càng cao → LLM context quality càng tốt. Nhưng vì đọc top-5, rank 2 vs rank 1 impact không lớn."

**Why ask:** Test hiểu advanced metrics

**Red flags:**
- ❌ "MRR là gì?" (phải hiểu metric mình báo cáo)
- ❌ "0.474 là failed" (không, là acceptable)

---

### Q5.4: "Làm sao tính rank? API có trả rank không?"

**Expected Answer:**
> "**Rank calculation:**
> 
> 1. API trả list ordered by similarity:
> ```json
> ["REQ-04", "REQ-01", "TEC-02", ...]
> ```
> 
> 2. Evaluation script find relevant doc position:
> ```python
> for i, result in enumerate(results):
>     if result['doc_id'] in relevant_docs:
>         rank = i + 1  # 0-based → 1-based
> ```
> 
> 3. **API không trả rank** vì:
>    - Rank = implicit trong list order
>    - Client có thể tự tính `rank = index + 1`
>    - Keep API response minimal (YAGNI)
> 
> **Rank chỉ dùng cho evaluation**, không dùng cho production logic."

**Why ask:** Test hiểu separation giữa API và evaluation

**Red flags:**
- ❌ "API phải trả rank" (over-engineering)
- ❌ Không biết rank tính từ đâu

---

## 6. Scalability & Future

### Q6.1: "Scale to 10,000 docs - gì sẽ break?"

**Expected Answer:**
> "**Potential issues:**
> 
> 1. **Index performance:**
>    - ivfflat với lists=100 → suboptimal cho 10K
>    - Solution: Switch to HNSW hoặc tăng lists to 1000
> 
> 2. **Ingest time:**
>    - 10K docs × embedding API = slow
>    - Solution: Batch parallel, rate limit handling
> 
> 3. **Storage:**
>    - 10K × 1536 dims × 4 bytes = ~60MB vector data → OK
>    - Text storage có thể lớn hơn
> 
> 4. **Query latency:**
>    - SQL scan 10K rows → slower
>    - Solution: Optimize index, consider sharding
> 
> **Won't break:**
> - Architecture still valid
> - Security model scales
> - Retrieval logic unchanged"

**Why ask:** Test thinking về production scale

**Red flags:**
- ❌ "Không có vấn đề gì" (unrealistic)
- ❌ "Phải rewrite everything" (overkill)

---

### Q6.2: "W4 cần gì từ retrieval layer?"

**Expected Answer:**
> "**W4 RAG Q&A cần:**
> 
> 1. **Top-k chunks** (đã có):
>    - Text content → pass to LLM
>    - doc_id → for citation
>    - similarity → filter threshold (nếu cần)
> 
> 2. **Additional features (nice-to-have):**
>    - Chunk metadata: section, page number
>    - Original document title
>    - Multiple relevant docs (not just top 1)
> 
> 3. **API không cần thay đổi:**
>    - Current response đủ thông tin
>    - W4 chỉ cần wrap `/search` + LLM generation
> 
> **New endpoint W4:** `/ask` = `/search` + LLM + citation format"

**Why ask:** Test understanding của big picture

**Red flags:**
- ❌ "Phải modify retriever nhiều" (không cần)
- ❌ Không nghĩ về citations

---

### Q6.3: "Nếu documents update frequently - làm sao?"

**Expected Answer:**
> "**Current approach:** Offline ingest, chạy manual
> 
> **For frequent updates:**
> 
> 1. **Incremental ingest:**
>    - Only embed new/changed docs
>    - Track version/timestamp
>    - UPDATE existing, INSERT new
> 
> 2. **Invalidation:**
>    - Delete chunks of removed docs
>    - Soft-delete với `is_active` flag
> 
> 3. **Automation:**
>    - Webhook khi doc change
>    - Scheduled batch update (cron)
>    - Queue-based ingestion (Celery)
> 
> 4. **Tradeoff:**
>    - Complexity ↑
>    - Stale data risk ↓
>    - Cost: more API calls
> 
> **W3 scope:** Manual ingest OK cho training. Production cần automation."

**Why ask:** Test thinking về real-world requirements

**Red flags:**
- ❌ "Re-ingest everything mỗi lần" (inefficient)
- ❌ Không nghĩ về delete/update strategy

---

## 7. Alternative Approaches

### Q7.1: "Nếu dùng Qdrant thay vì pgvector - khác gì?"

**Expected Answer:**
> "**Qdrant (vector DB specialized):**
> - ✅ Purpose-built for vectors
> - ✅ Better performance large-scale
> - ✅ Advanced features: filtering, hybrid search
> - ❌ Another service to run
> - ❌ Overkill cho 15 docs
> 
> **pgvector (Postgres extension):**
> - ✅ Reuse existing Postgres
> - ✅ Familiar SQL
> - ✅ ACID guarantees
> - ❌ Not specialized for vectors
> - ❌ Performance ceiling lower
> 
> **Decision:** pgvector vì training kit đã có Postgres, không muốn add service. Production có thể consider Qdrant nếu scale >100K."

**Why ask:** Test biết alternatives và trade-offs

**Red flags:**
- ❌ "Qdrant tốt hơn pgvector" (depends on context)
- ❌ Không biết Qdrant/Pinecone/Weaviate

---

### Q7.2: "Hybrid search (BM25 + vector) - khi nào cần?"

**Expected Answer:**
> "**Hybrid = Keyword (BM25) + Semantic (vector)**
> 
> **Khi nào cần:**
> - Queries có exact terms (product codes, IDs)
> - Domain có jargon (medical, legal)
> - User muốn exact match + fuzzy match
> 
> **Example where helps:**
> - Query: 'REQ-01 deadline'
> - Pure vector: Có thể miss vì focus semantic
> - Hybrid: BM25 catch 'REQ-01' exact + vector catch 'deadline' semantic
> 
> **W3 không cần vì:**
> - Queries natural language
> - No special codes/IDs
> - Semantic search đủ (100% recall)
> 
> **Implementation:** Elasticsearch có hybrid, hoặc manual combine BM25 + vector scores."

**Why ask:** Test knowing when to use what approach

**Red flags:**
- ❌ "Hybrid luôn tốt hơn" (không, depends)
- ❌ Không biết BM25 là gì

---

### Q7.3: "Reranking với cross-encoder - explain approach?"

**Expected Answer:**
> "**Two-stage retrieval:**
> 
> **Stage 1: Fast retrieval (bi-encoder)**
> - Current approach: query embedding vs doc embeddings
> - Fast: pre-computed embeddings
> - Retrieve top-100 candidates
> 
> **Stage 2: Accurate rerank (cross-encoder)**
> - Input: (query, doc) pair together
> - Model: BERT-based cross-encoder
> - Slow: compute for each pair
> - Rerank top-100 → top-5
> 
> **Trade-off:**
> - ✅ Better ranking: MRR 0.47 → 0.65+
> - ✅ Top-1 accuracy improve: 20% → 40%+
> - ❌ Latency ↑ (~500ms)
> - ❌ Complexity ↑
> 
> **W3:** Skip vì 100% recall. W5+ có thể add nếu ranking quality critical."

**Why ask:** Test understanding của advanced techniques

**Red flags:**
- ❌ Không biết bi-encoder vs cross-encoder
- ❌ "Chỉ cần 1 stage" (không biết trade-offs)

---

## 8. Process & Collaboration

### Q8.1: "Nếu W4 teammate modify retriever - làm sao ensure no break?"

**Expected Answer:**
> "**Testing strategy:**
> 
> 1. **Unit tests:**
>    - `test_w3_security.py` (5 tests)
>    - Run: `pytest tests/test_w3_security.py`
>    - Must pass trước khi merge
> 
> 2. **Regression tests:**
>    - `pytest tests/test_mock_jira.py` (W2)
>    - `python scripts/smoke_test.py`
>    - Ensure no break existing features
> 
> 3. **Evaluation benchmark:**
>    - `python scripts/evaluate_retrieval.py`
>    - Recall@5 phải ≥ 80% (current 100%)
>    - If drop significantly → investigate
> 
> 4. **Code review:**
>    - Check SQL WHERE clause intact
>    - No post-filter logic
>    - Embedding model unchanged
> 
> 5. **Documentation:**
>    - Update `w3_walkthrough.md` nếu logic change
>    - Comment trade-offs in code"

**Why ask:** Test collaboration mindset

**Red flags:**
- ❌ "Không cần test, code đơn giản" (naive)
- ❌ Không nghĩ về teammate modify code

---

### Q8.2: "Làm sao debug khi recall drop to 70%?"

**Expected Answer:**
> "**Debug checklist:**
> 
> 1. **Check data:**
>    - `SELECT COUNT(*) FROM document_chunks` = 15?
>    - `SELECT DISTINCT project_id` = ALPHA/BETA/GAMMA?
>    - Embeddings not NULL?
> 
> 2. **Check queries:**
>    - Embedding model unchanged?
>    - API key valid?
>    - Query embedding shape = 1536?
> 
> 3. **Check SQL:**
>    - WHERE clause intact?
>    - ORDER BY correct?
>    - Index used? (EXPLAIN ANALYZE)
> 
> 4. **Check eval script:**
>    - Gold data unchanged?
>    - Logic bug in hit detection?
> 
> 5. **Analyze misses:**
>    - Which queries failed?
>    - Pattern in failures?
>    - Similarity scores low?
> 
> 6. **Compare with baseline:**
>    - Run on known-good commit
>    - Diff results.json"

**Why ask:** Test debugging skills

**Red flags:**
- ❌ "Không biết debug từ đâu" (lack methodology)
- ❌ Panic thay vì systematic approach

---

## 9. Red Flags Summary

**Mentor sẽ concern nếu thấy:**

### Critical (Must fix)
- ❌ Security filter ở Python thay vì SQL
- ❌ Không hiểu 2 luồng INGEST vs RETRIEVE
- ❌ SQL injection vulnerable
- ❌ Không test cross-project leak

### Major (Should explain well)
- ❌ Không justify embedding model choice
- ❌ Không tính cost (~$0.0002)
- ❌ Claim 100% recall mà không critical thinking
- ❌ Không biết alternatives (Qdrant, HNSW, hybrid)

### Minor (Good to know)
- ❌ Không nghĩ về scale to 10K docs
- ❌ Không hiểu MRR/Top-1 metrics
- ❌ Over-engineering (thêm rank vào API)
- ❌ Premature optimization

---

## 10. Strong Signals (Impressed Mentor)

**Mentor sẽ impressed nếu:**

### Technical Depth
- ✅ Explain cosine vs L2 với normalized vectors
- ✅ Justify ivfflat vs HNSW cho 15 docs
- ✅ Understand bi-encoder vs cross-encoder
- ✅ Know when hybrid search needed

### Business Thinking
- ✅ Calculate cost ($0.0002 for 15 docs)
- ✅ Explain khi nào optimize, khi nào không
- ✅ Trade-off complexity vs benefit
- ✅ Think about W4 requirements

### Process Maturity
- ✅ Comprehensive tests (security, regression, eval)
- ✅ Debug methodology systematic
- ✅ Documentation complete
- ✅ Think about teammate collaboration

### Critical Thinking
- ✅ Question 100% recall (small corpus effect)
- ✅ Identify Top-1=20% improvement paths
- ✅ Anticipate scale challenges
- ✅ Know limitations openly

---

## 11. How to Prepare

### Before Demo
1. ✅ Chạy lại evaluation: `python scripts/evaluate_retrieval.py`
2. ✅ Test API live: `curl -X POST .../search`
3. ✅ Run all tests: `pytest tests/`
4. ✅ Check metrics: Recall, Top-1, MRR
5. ✅ Review trade-offs: embedding, chunk, index

### During Demo
1. ✅ Start with results (100% recall)
2. ✅ Show architecture (2 flows)
3. ✅ Demo security (cross-project test)
4. ✅ Explain metrics (Top-1, MRR)
5. ✅ Discuss trade-offs transparently

### Q&A Strategy
1. ✅ Listen full question trước
2. ✅ Pause 2-3 sec suy nghĩ
3. ✅ Answer structure: "Yes/No + Because + Example"
4. ✅ Say "I don't know" nếu không biết (better than guess)
5. ✅ Ask clarifying question nếu unclear

---

## Final Checklist

**Mentor expect bạn hiểu:**
- [ ] RAG big picture (retrieval + generation)
- [ ] 2 flows riêng biệt (ingest offline, retrieve online)
- [ ] Embedding concept (text → vector)
- [ ] Security implementation (SQL WHERE)
- [ ] Metrics meaning (Recall, Top-1, MRR)
- [ ] Trade-offs reasoning (embedding, chunk, index)
- [ ] Scale considerations (10K docs)
- [ ] Alternative approaches (Qdrant, hybrid, reranking)
- [ ] Testing strategy (security, eval, regression)
- [ ] Cost awareness (~$0.0002)

**Good luck với demo! 🚀**
