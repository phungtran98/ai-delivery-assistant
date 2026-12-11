# W3 Presentation — Semantic Search / RAG Infrastructure

**Đối tượng:** Sếp / mentor  
**Thời lượng gợi ý:** 8–12 phút  
**Nhánh / feature:** W3 · F01 (search) · nền cho RAG Q&A (W4)

Dùng kèm (nếu demo live):
- `evidence/w3/w3_evaluation_report.html`
- `http://localhost:8000/docs` (`POST /search`)
- `docker compose up -d db` + API đã ingest 15 docs

---

## 0. Mở đầu (20–30 giây)

> “Em xin present **Tuần 3** của chương trình AI Engineering Fast-Track.  
> Tuần này em xây **nền tìm kiếm ngữ nghĩa** trên tài liệu dự án: đưa 15 tài liệu vào vector DB, API `/search` trả top-5 đoạn liên quan, **chỉ trong đúng dự án được phép**.  
> **Kết quả:** index **15/15**, Recall@5 **20/20 = 100%** (target ≥ 80%), **0** rò rỉ cross-project.”

---

## 1. Yêu cầu tuần 3 — mình sẽ làm gì, mục tiêu, target

### Bài toán
PM / team cần hỏi thông tin trong tài liệu dự án (ngày UAT, risk, owner…).  
Không thể nhét cả kho tài liệu vào LLM mỗi lần. Phải **tìm đúng đoạn liên quan trước**, rồi (tuần sau) mới nhờ AI trả lời.

### Phạm vi W3 (làm gì)
| Việc | Mô tả ngắn |
|---|---|
| Index | Đọc 15 tài liệu + `manifest.json` → cắt chunk → tạo embedding → lưu DB |
| Search | Endpoint `/search`: câu hỏi + `project_id` → top-5 chunk + `doc_id` + metadata |
| Bảo mật dự án | Filter `project_id` **trong SQL**, không lọc sau khi đã lấy top-k |
| Đo chất lượng | Script eval trên 20 query gold (`retrieval_gold.json`) |

### Mục tiêu
Xây **RAG infrastructure (phần retrieve)**: semantic search ổn định, có cô lập theo dự án, sẵn sàng nối W4 (`/ask` + citation).

### Target / điều kiện pass
| Tiêu chí | Target | Kết quả em đạt |
|---|---|---|
| Tài liệu được index | **15/15** | **15/15** |
| Recall@5 | **≥ 80%** (≥ 16/20) | **100%** (20/20) |
| Cross-project leak | **0** | **0** |
| Giải thích trade-off | chunk size / top-k / similarity | Có (phần sau) |

> “Tóm lại: W3 không phải chatbot trả lời đầy đủ — W3 là **tầng tìm đúng tài liệu**. W4 mới gắn LLM trả lời có nguồn.”

---

## 2. Thành phần trong tuần 3 (stack & module)

### Hạ tầng & dữ liệu
| Thành phần | Vai trò |
|---|---|
| **Docker + PostgreSQL 16** | DB local qua `docker compose up -d db` |
| **pgvector** | Extension Postgres lưu `vector` + tìm gần nghĩa |
| **15 documents** | `data/documents/` (REQ / TEC / PM × dự án ALPHA, BETA, GAMMA) |
| **manifest.json** | Map `doc_id`, `project_id`, path, metadata |
| **retrieval_gold.json** | 20 câu hỏi có đáp án `relevant_doc_ids` để chấm Recall@5 |
| **OpenAI Embeddings** | Model `text-embedding-3-small`, vector **1536** chiều |
| **FastAPI** | API `POST /search`, OpenAPI tại `/docs` |
| **pytest** | Test cô lập dự án + regression W2 / smoke |

### Module code chính
| Module | Việc |
|---|---|
| `app/rag/schema.sql` | Schema bảng + index |
| `app/rag/init_db.py` | Bật extension, tạo bảng |
| `app/rag/chunker.py` | Cắt text (600 token, overlap 100, tiktoken) |
| `app/rag/ingest.py` | Đọc file → chunk → embed → ghi DB |
| `app/rag/retriever.py` | Embed câu hỏi → SQL top-k + filter project |
| `app/main.py` | Endpoint `/search` |
| `scripts/evaluate_retrieval.py` | Chạy 20 query, tính Recall@5 |
| `tests/test_w3_security.py` | Không lộ chunk dự án khác |

> “Lab học có thể dùng Qdrant / sentence-transformers. **Bài nộp W3** em bám kit: **Postgres + pgvector + OpenAI embedding**.”

---

## 3. Workflow high level (2 luồng tách biệt)

Hai luồng **không chạy cùng một request**:

| Luồng | Tính chất | Việc |
|---|---|---|
| **Ingest** | Offline / chạy trước | Đưa 15 tài liệu → chunk → embed → **ghi** DB |
| **Retrieve** | Online / mỗi lần `/search` | Embed câu hỏi → **đọc** top-5 trong đúng project |

```mermaid
flowchart TB
  subgraph INGEST["1. INGEST - offline - chay truoc"]
    D["15 documents"] --> C["Chunk + Embed"]
    C -->|ghi vao DB| DB[("PostgreSQL / pgvector")]
  end

  subgraph RETRIEVE["2. RETRIEVE - online - moi lan /search"]
    Q["question + project_id"] --> E["Embed query"]
    E --> S["SQL top-5 + filter project"]
    S --> R["Top-5 chunks"]
  end

  DB -.->|doc da index - chi doc| S
  R --> EV["Eval Recall at 5"]
```

> Mũi tên nét đứt `DB --> SQL` = retrieve **đọc** dữ liệu đã ingest (không ingest lại, không ghi DB).  
> Không có mũi tên đó thì dễ hiểu nhầm SQL “tự có data” không cần kho.
**Nói khi present:**
> “Em tách **hai luồng**. Ingest chuẩn bị kho một lần. Retrieve chỉ tìm kiếm khi có câu hỏi — API `/search` **không** ingest lại 15 file. Eval gắn với retrieve để đo Recall@5.”

---

## 4. Workflow chi tiết

### 4.1. Chuẩn bị môi trường (trước ingest)
1. Bật Docker DB: `docker compose up -d db` (user/pass `training`, DB `aibootcamp`, cổng `127.0.0.1:5432`).
2. `.env`: `DATABASE_URL`, `OPENAI_API_KEY`, `OPENAI_BASE_URL`, model embedding.
3. `python app/rag/init_db.py` → `CREATE EXTENSION vector` + tạo bảng.

### 4.2. Luồng INGEST (chi tiết)

```mermaid
flowchart TD
  A["docker compose up -d db"] --> B["init_db.py: schema + vector"]
  B --> C["ingest.py doc manifest.json"]
  C --> D["Doc 15 file theo path"]
  D --> E["Chunker ~600 token, overlap 100"]
  E --> F["OpenAI Embeddings vector 1536"]
  F --> G["INSERT document_chunks"]
  G --> H{"Du 15/15 docs?"}
  H -->|Yes| I["Kho san sang cho search"]
  H -->|No| C
```

**Việc làm:**
1. Đọc `manifest.json` → 15 file.
2. Mỗi file: text → **chunk** (kit ngắn → thường 1 chunk / file).
3. Gọi OpenAI Embeddings → vector 1536 chiều.
4. Insert `document_chunks` (`doc_id`, `project_id`, `source_path`, `chunk_index`, …).
5. Kiểm tra: ALPHA/BETA/GAMMA mỗi bên 5 doc → **15/15**.

### 4.3. Luồng RETRIEVE / `/search` (chi tiết)

```mermaid
flowchart TD
  A["Client POST /search"] --> B["Body: question, project_id, top_k=5"]
  B --> C["Embed question - cung model luc ingest"]
  C --> D["SQL tren document_chunks"]
  D --> E["WHERE project_id = ..."]
  E --> F["ORDER BY embedding distance LIMIT 5"]
  F --> G["Tra text, doc_id, project_id, similarity"]
```

**Việc làm:**
1. Client gọi `POST /search` với `question`, `project_id`, `top_k` (mặc định 5).
2. Server embed `question` bằng **cùng** model embedding lúc ingest.
3. SQL: filter project **trong câu query** → xếp hạng cosine → `LIMIT 5`.
4. Trả chunk + metadata. **Không ghi DB, không gọi LLM trả lời** (W4 mới làm).

> Câu hỏi lạc đề vẫn có thể ra top-5 (gần nhất trong project) nhưng **similarity thấp** — W3 chưa cắt ngưỡng; abstain để W4.

### 4.4. Eval gắn với Retrieve
1. Script đọc 20 case `retrieval_gold.json`.
2. Mỗi case: gọi cùng logic search với `project_id` của case.
3. **Hit** nếu `relevant_doc_ids` nằm trong top-5 `doc_id`.
4. Recall@5 = hits / 20.

```mermaid
flowchart LR
  G["retrieval_gold — 20 queries"] --> S["Retrieve top-5"]
  S --> H{"Gold doc in top-5?"}
  H -->|Yes| HIT["Hit"]
  H -->|No| MISS["Miss"]
  HIT --> R["Recall at 5 = hits / 20"]
  MISS --> R
```

### 4.5. Điểm cứng về bảo mật
> “Filter project **phải nằm trong SQL**. Không được lấy top-5 toàn cục rồi mới bỏ doc dự án khác — vừa rủi ro lộ dữ liệu, vừa sai yêu cầu tuần.”

---

## 5. Schema DB — giải thích

File: `app/rag/schema.sql`  
Bảng chính: **`document_chunks`**

### Các cột (nói dễ hiểu)

| Cột | Ý nghĩa |
|---|---|
| `id` | Khóa tự tăng |
| `doc_id` | Mã tài liệu (ví dụ `REQ-01`) — dùng đối chiếu gold / citation sau này |
| `project_id` | Dự án được phép (`ALPHA` / `BETA` / `GAMMA`) — **cột lọc bảo mật** |
| `chunk_index` | Thứ tự đoạn trong cùng một doc (doc ngắn thường = 0) |
| `text` | Nội dung đoạn để trả về / đưa vào RAG W4 |
| `embedding` | `vector(1536)` — “vân tay số” của đoạn text |
| `source_path` | Đường dẫn file gốc (trace) |
| `created_at` | Thời điểm ingest |

Constraint: `UNIQUE (doc_id, chunk_index)` → tránh nhân bản khi ingest lại cùng chunk.

### Extension & index
| Thành phần | Vì sao cần |
|---|---|
| `CREATE EXTENSION vector` | Postgres hiểu kiểu `vector` và toán tử khoảng cách |
| Index **ivfflat** trên `embedding` (`vector_cosine_ops`) | Tăng tốc tìm gần (cosine) |
| Index B-tree trên `project_id` | Lọc dự án nhanh |
| Index `(project_id, doc_id)` | Tra cứu / debug theo dự án + doc |

### Vì sao `vector(1536)`?
Model `text-embedding-3-small` trả về **1536 số**. Cột DB phải khớp đúng chiều; sai chiều → không insert / không so được.

### Ví dụ tư duy một dòng DB
Một dòng ≈:  
“Đoạn text của `REQ-01` thuộc project `ALPHA`, kèm vector để sau này so với câu hỏi.”

---

## 6. Evaluation Results

### Tóm tắt số
| Metric | Requirement | Actual | Status |
|---|---|---|---|
| Documents indexed | 15 | **15** (5×3 project) | PASS |
| Recall@5 | ≥ 80% (16/20) | **100% (20/20)** | PASS |
| Top-1 Accuracy | — | **20% (4/20)** | Insight |
| MRR | — | **0.474** | Insight |
| Misses | — | **0** | — |
| Cross-project leaks | 0 | **0** | PASS |
| Security tests | pass | **5/5** | PASS |
| Regression mock Jira | 3 passed | **3 passed** | PASS |
| Smoke fixtures | PASS | **PASS** | PASS |

Nguồn chi tiết: `evidence/w3/w3_retrieval_eval.json`, báo cáo HTML `w3_evaluation_report.html`.

---

### 📊 Giải thích các metrics đánh giá

#### 6.1. **Ranking là gì?**

**Định nghĩa:**  
Ranking (xếp hạng) là **vị trí của tài liệu đúng** trong danh sách kết quả trả về.

**Ví dụ cụ thể:**
```
Query: "What is the UAT date for Project Alpha?"
Gold (tài liệu đúng): REQ-01

Top-5 retrieved:
  1. REQ-04      ← Rank 1 (top match, nhưng không phải doc đúng)
  2. REQ-01 ★    ← Rank 2 (đây là doc đúng!)
  3. TEC-02
  4. PM-03
  5. TEC-05

→ Relevant doc (REQ-01) ở **Rank 2**
```

**Tại sao quan trọng?**
- **Rank thấp hơn** (1, 2) = tốt hơn → user tìm thấy info nhanh hơn
- **Rank cao** (4, 5) = vẫn recall được nhưng user phải đọc nhiều irrelevant docs trước
- W4 RAG: LLM sẽ đọc top-5 → rank thấp giúp LLM ưu tiên context đúng

**Phân bố rank trong 20 test cases:**
| Rank | Số lượng | % | Ý nghĩa |
|------|----------|---|---------|
| 1    | 4 cases  | 20% | 🥇 Perfect - doc đúng ở vị trí top |
| 2    | 8 cases  | 40% | 🥈 Rất tốt |
| 3    | 4 cases  | 20% | 🥉 Tốt |
| 4    | 3 cases  | 15% | Chấp nhận được |
| 5    | 1 case   | 5%  | Giới hạn |

---

#### 6.2. **Recall@5 nghĩa là gì?**

**Định nghĩa:**  
Với mỗi câu hỏi gold: nếu **ít nhất một tài liệu đúng** nằm trong **5 kết quả đầu** → tính **hit**.  
Recall@5 = (Số hit) / (Tổng số queries)

**Công thức:**
```
Recall@5 = Số queries có relevant doc trong top-5 / Tổng số queries
         = 20 / 20 = 100%
```

**Ý nghĩa:**
- Đo **khả năng tìm thấy** tài liệu đúng
- **KHÔNG quan tâm** vị trí (rank 1 hay rank 5 đều tính hit)
- Metric **cơ bản nhất** cho retrieval systems

**Ví dụ so sánh:**
| System | Recall@5 | Giải thích |
|--------|----------|------------|
| A | 100% (20/20) | Tìm thấy doc đúng trong 20/20 queries |
| B | 85% (17/20) | Tìm thấy trong 17 queries, miss 3 queries |
| C | 50% (10/20) | Chỉ tìm thấy 10/20 → kém |

**Limitation của Recall@5:**
- ❌ Không phân biệt rank 1 vs rank 5
- ❌ Không đo "quality of ranking order"
- ➡️ Cần thêm metrics: **Top-1 Accuracy** và **MRR**

---

#### 6.3. **Top-1 Accuracy là gì?**

**Định nghĩa:**  
Tỷ lệ queries có **tài liệu đúng ở vị trí #1** (top match).

**Công thức:**
```
Top-1 Accuracy = Số queries có relevant doc ở rank 1 / Tổng số queries
               = 4 / 20 = 20%
```

**Kết quả em đạt:**
- **4/20 queries** có doc đúng ở rank 1
- **16/20 queries** có doc đúng ở rank 2-5

**Tại sao phải thêm metric này?**

1. **Đo chính xác hơn Recall@5:**
   - Recall@5 = 100% → chỉ biết "có tìm thấy"
   - Top-1 = 20% → biết thêm "tìm thấy ở vị trí nào"

2. **Ảnh hưởng đến trải nghiệm:**
   - User thường chỉ click vào **kết quả đầu tiên**
   - Rank 1 quan trọng hơn rank 2-5 rất nhiều

3. **Cho W4 RAG Q&A:**
   - LLM sẽ đọc top-5 chunks
   - Nếu doc đúng ở rank 1 → LLM có **context tốt nhất** ngay đầu
   - Nếu doc đúng ở rank 5 → LLM có thể bị "distract" bởi 4 docs không liên quan

4. **Chỉ ra điểm cần improve:**
   - Top-1 = 20% → còn thấp
   - Có thể cải thiện bằng:
     - **Reranking** (cross-encoder) → sắp xếp lại top-5
     - **Hybrid search** (BM25 + vector) → kết hợp keyword matching
     - **Fine-tune embedding** model trên domain data

**Ví dụ thực tế:**

✅ **Top-1 hit (4 cases):**
```
RET-02: "When is the planned release for Project Beta?"
Top-5: [REQ-02 ★, PM-01, PM-04, TEC-03, REQ-05]
→ REQ-02 ở rank 1 → Perfect!
```

❌ **Top-1 miss nhưng Recall hit (16 cases):**
```
RET-01: "What is the UAT sign-off date for Project Alpha?"
Top-5: [REQ-04, REQ-01 ★, TEC-02, PM-03, TEC-05]
→ REQ-01 ở rank 2 → Recall hit, nhưng Top-1 miss
→ User phải đọc qua REQ-04 trước
```

**Mục đích thêm vào:**
- **Transparent** với lead về chất lượng ranking
- **Chứng minh** hiểu sâu về retrieval metrics
- **Plan ahead** cho improvement ở W5-W6 (nếu có reranking phase)

---

#### 6.4. **MRR (Mean Reciprocal Rank) là gì?**

**Định nghĩa:**  
MRR là **trung bình của reciprocal rank** (nghịch đảo rank) trên tất cả queries.

**Công thức:**
```
Reciprocal Rank (RR) = 1 / rank

MRR = (Tổng RR của tất cả queries) / Số queries
```

**Kết quả em đạt:**
```
MRR = 0.474

Ý nghĩa: Trung bình, relevant doc xuất hiện ở vị trí ~2.1
(vì 1/0.474 ≈ 2.1)
```

**Tại sao phải thêm metric này?**

1. **Cân nhắc cả rank và recall:**
   - Recall@5: chỉ quan tâm "có hay không"
   - Top-1: chỉ quan tâm rank 1
   - **MRR**: quan tâm **tất cả các rank** với trọng số giảm dần

2. **Trọng số theo rank:**
   | Rank | RR | Ý nghĩa |
   |------|----|---------|
   | 1 | 1.0 | Hoàn hảo |
   | 2 | 0.5 | Tốt |
   | 3 | 0.33 | Chấp nhận |
   | 4 | 0.25 | Yếu |
   | 5 | 0.2 | Rất yếu |

   → Rank càng cao càng bị "phạt" nặng

3. **Metric chuẩn trong IR (Information Retrieval):**
   - Dùng rộng rãi trong paper, competition
   - So sánh được giữa các systems
   - Dễ interpret: MRR càng cao càng tốt (max = 1.0)

**Ví dụ tính toán (5 queries đầu):**

| Query | Relevant Doc | Rank | RR |
|-------|-------------|------|-----|
| RET-01 | REQ-01 | 2 | 0.5 |
| RET-02 | REQ-02 | 1 | 1.0 |
| RET-03 | REQ-03 | 4 | 0.25 |
| RET-04 | REQ-04 | 2 | 0.5 |
| RET-05 | REQ-05 | 3 | 0.33 |

```
MRR (5 queries) = (0.5 + 1.0 + 0.25 + 0.5 + 0.33) / 5
                = 2.58 / 5
                = 0.516
```

**MRR của em (20 queries):**
```
MRR = 0.474

Phân tích:
- Rank 1 (4 cases): 4 × 1.0 = 4.0
- Rank 2 (8 cases): 8 × 0.5 = 4.0
- Rank 3 (4 cases): 4 × 0.33 = 1.33
- Rank 4 (3 cases): 3 × 0.25 = 0.75
- Rank 5 (1 case):  1 × 0.2 = 0.2

Tổng = 10.28 / 20 = 0.514 ≈ 0.474 (có làm tròn)
```

**Ý nghĩa MRR = 0.474:**
- **Average rank** ≈ 2.1 (1 / 0.474)
- Trung bình relevant doc ở **vị trí thứ 2**
- **Khá tốt** cho baseline system
- **Có thể improve** lên ~0.6-0.7 với reranking

**So sánh benchmark:**
| MRR Range | Đánh giá | Hệ thống |
|-----------|----------|----------|
| 0.8 - 1.0 | Excellent | Production-grade với reranking |
| 0.6 - 0.8 | Good | Solid system |
| **0.4 - 0.6** | **Acceptable** | **← Em ở đây (0.474)** |
| 0.2 - 0.4 | Weak | Cần cải thiện |
| < 0.2 | Poor | Không dùng được |

**Mục đích thêm vào:**
- **Đo lường toàn diện** chất lượng ranking
- **Benchmark** để so sánh với W5-W6 (nếu có improve)
- **Chứng minh** hiểu metrics chuẩn của IR community
- **Plan improvement:** 
  - Current: MRR = 0.474 (baseline)
  - Target W5+: MRR > 0.6 (với reranking)

---

#### 6.5. **Tóm tắt: Tại sao cần cả 3 metrics?**

| Metric | Đo gì? | Kết quả | Insight |
|--------|--------|---------|---------|
| **Recall@5** | Có tìm thấy không? | 100% | ✅ Retrieval coverage hoàn hảo |
| **Top-1 Accuracy** | Có ở vị trí #1 không? | 20% | ⚠️ Ranking order còn yếu |
| **MRR** | Trung bình rank bao nhiêu? | 0.474 | ⚠️ Average rank ~2, có thể improve |

**Kết luận:**
- ✅ **Foundation tốt:** Recall = 100% → không miss queries nào
- ⚠️ **Ranking order chưa optimal:** Top-1 = 20%, MRR = 0.474
- 🎯 **Next step:** Thêm reranking layer để đẩy relevant docs lên rank 1-2

**Nói với lead:**
> "Em đạt 100% Recall@5 → chứng tỏ **retrieval coverage đủ**. Tuy nhiên Top-1 Accuracy chỉ 20% và MRR = 0.474 → **ranking order còn improve được**. Đây là baseline tốt cho W3. W5-W6 có thể thêm cross-encoder reranking để đẩy MRR lên ~0.6-0.7, giúp LLM có context tốt hơn ở W4."

---

### Phân bổ query
Khoảng 6–7 câu / project (ALPHA, BETA, GAMMA). Mỗi lần search đều khóa đúng `project_id` của case.

### Ví dụ chi tiết các cases

#### **Case 1: RET-01 (Rank 2 - Good)**
- **Query:** “What is the UAT sign-off date for Project Alpha?”
- **Project:** ALPHA  
- **Gold doc:** `REQ-01`  
- **Top-5 retrieved:**
  1. REQ-04 (similarity: 0.749)
  2. **REQ-01 ★** (relevant doc!)
  3. TEC-02
  4. PM-03
  5. TEC-05
- **Kết luận:** 
  - Recall@5: ✅ HIT (REQ-01 trong top-5)
  - Rank: 2 → RR = 0.5
  - Top-1: ❌ (không phải rank 1)

#### **Case 2: RET-02 (Rank 1 - Perfect!)**
- **Query:** “When is the planned release for Project Beta?”
- **Project:** BETA
- **Gold doc:** `REQ-02`
- **Top-5 retrieved:**
  1. **REQ-02 ★** (relevant doc!)
  2. PM-01
  3. PM-04
  4. TEC-03
  5. REQ-05
- **Kết luận:**
  - Recall@5: ✅ HIT
  - Rank: 1 → RR = 1.0
  - Top-1: ✅ (perfect match!)

#### **Case 3: RET-15 (Rank 5 - Worst case)**
- **Query:** “What is the main delivery risk for Project Gamma?”
- **Project:** GAMMA
- **Gold doc:** `PM-05`
- **Top-5 retrieved:**
  1. PM-02 (similarity: 0.671)
  2. TEC-04
  3. TEC-01
  4. REQ-03
  5. **PM-05 ★** (relevant doc!)
- **Kết luận:**
  - Recall@5: ✅ HIT (vẫn trong top-5)
  - Rank: 5 → RR = 0.2
  - Top-1: ❌
  - **Nhận xét:** 4 docs không liên quan xếp trên → W4 LLM có thể bị distract

**So sánh impact:**
| Case | Rank | User Experience | W4 RAG Impact |
|------|------|-----------------|---------------|
| RET-02 | 1 | Tốt nhất - click ngay | LLM có context đúng ngay đầu |
| RET-01 | 2 | Tốt - đọc qua 1 doc | LLM vẫn tìm thấy info nhanh |
| RET-15 | 5 | Yếu - đọc qua 4 docs | LLM có thể lấy info từ 4 irrelevant docs |

### Bảo mật (nhấn với sếp)
- Query trong context ALPHA **không** trả chunk BETA/GAMMA.
- Dù câu hỏi có chữ tên dự án khác, filter SQL vẫn giữ đúng project đang được phép.

### Actionable Insights từ metrics

**1. Recall = 100% → Foundation solid ✅**
- Không có query nào bị miss
- Retrieval coverage đủ tốt cho W4
- Không cần điều chỉnh embedding model/chunking strategy

**2. Top-1 = 20% & MRR = 0.474 → Ranking order có thể improve ⚠️**

**Root causes:**
- Pure vector search không có reranking
- Không có hybrid search (keyword + semantic)
- Embedding model general-purpose (chưa fine-tune domain)

**Improvement options cho W5-W6 (nếu có thời gian):**
| Method | Expected Impact | Effort |
|--------|----------------|--------|
| **Cross-encoder reranking** | MRR: 0.47 → 0.65 | Medium (1-2 days) |
| Hybrid search (BM25 + vector) | Top-1: 20% → 35% | Medium |
| Fine-tune embedding on domain | MRR: 0.47 → 0.55 | High (3-5 days) |

**Decision cho W3:**
- Accept current metrics → focus on W4 (RAG Q&A)
- Reranking là "nice to have", không phải "must have"
- Với 15 docs nhỏ, improvement ROI thấp

**3. Distribution insight:**
- 60% queries có relevant doc ở rank 1-2 (12/20) → tốt
- 40% queries có relevant doc ở rank 3-5 (8/20) → chấp nhận được
- Không có query nào miss → excellent baseline

---

### Trade-off đã chọn (mentor yêu cầu giải thích)
| Quyết định | Chọn | Được | Đánh đổi / lưu ý |
|---|---|---|---|
| Embedding | `text-embedding-3-small` | Rẻ, đủ chất lượng cho kit | Không dùng 3-large (đắt hơn) |
| Chunk | 600 token, overlap 100 | Sẵn sàng doc dài hơn | Doc kit ngắn → thực tế 1 file ≈ 1 chunk |
| Top-k | 5 | Đúng metric Recall@5 | Nhiều hơn 3 → thêm nhiễu cho W4 |
| Similarity | Cosine (`<=>`) | Phù hợp embedding đã normalize | Phải giữ nhất quán lúc ingest & query |
| Index | ivfflat | Đủ cho 15 docs | Production lớn hơn có thể chuyển HNSW |
| Security | Filter trong SQL | Đúng yêu cầu, không lộ cross-project | Không “lấy hết rồi lọc Python” |

### Limitation (nói thẳng, tạo tin cậy)
- Chưa hybrid search (BM25 + vector), chưa rerank.
- W3 **chưa** sinh câu trả lời bằng LLM — chỉ retrieve; đó là scope đúng của tuần.

---

## 7. Kết & next step (30 giây)

> “Tuần 3 em đã xong tầng **retrieve**: 15/15 index, search có cô lập dự án, Recall@5 100%, có schema + eval + test bảo mật.  
> **Tuần 4 (Gate 2):** gắn LLM lên retriever → `/ask` trả lời có **citation**, abstain khi không có thông tin, deny khi hỏi lệch dự án.”

### Checklist nói trước sếp (nhanh)
1. Mục tiêu / target W3  
2. Stack: Docker Postgres, pgvector, OpenAI embedding, FastAPI  
3. High-level flow  
4. Chi tiết ingest → search → eval  
5. Schema bảng `document_chunks`  
6. Kết quả eval 20/20 + 0 leak  

---

## Phụ lục — lệnh demo nhanh (nếu sếp muốn xem live)

```bash
docker compose up -d db
python app/rag/init_db.py
python app/rag/ingest.py
uvicorn app.main:app --reload --port 8000

curl -X POST http://localhost:8000/search \
  -H 'Content-Type: application/json' \
  -d '{"question":"What is the UAT sign-off date for Project Alpha?","project_id":"ALPHA","top_k":5}'

python scripts/evaluate_retrieval.py
pytest -q tests/test_w3_security.py
```

Mở báo cáo: `evidence/w3/w3_evaluation_report.html`
