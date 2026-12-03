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
| Misses | — | **0** | — |
| Cross-project leaks | 0 | **0** | PASS |
| Security tests | pass | **5/5** | PASS |
| Regression mock Jira | 3 passed | **3 passed** | PASS |
| Smoke fixtures | PASS | **PASS** | PASS |

Nguồn chi tiết: `evidence/w3/w3_retrieval_eval.json`, báo cáo HTML `w3_evaluation_report.html`.

### Recall@5 nghĩa là gì?
Với mỗi câu hỏi gold: nếu **ít nhất tài liệu đúng** nằm trong **5 kết quả đầu** → tính **hit**.  
20 câu đều hit → Recall@5 = 1.0.

### Phân bổ query
Khoảng 6–7 câu / project (ALPHA, BETA, GAMMA). Mỗi lần search đều khóa đúng `project_id` của case.

### Ví dụ một case (RET-01)
- **Hỏi:** “What is the UAT sign-off date for Project Alpha?”
- **Project:** ALPHA  
- **Gold doc:** `REQ-01`  
- **Top-5 retrieved (ví dụ):** TEC-02, REQ-04, PM-03, TEC-05, **REQ-01**  
- **Kết luận:** `REQ-01` có trong top-5 → **HIT**  
- Similarity top có thể ~0.75 — đủ để retrieve; W4 sẽ dùng các đoạn này để trả lời có căn cứ.

### Bảo mật (nhấn với sếp)
- Query trong context ALPHA **không** trả chunk BETA/GAMMA.
- Dù câu hỏi có chữ tên dự án khác, filter SQL vẫn giữ đúng project đang được phép.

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
