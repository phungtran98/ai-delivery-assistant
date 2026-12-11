# Cách Thiết Kế Database Schema cho RAG System

**Context**: Week 3 - Xây dựng semantic search với pgvector cho 15 tài liệu dự án.

**Mục tiêu**: Hiểu quy trình suy luận từ yêu cầu → schema, không "nghĩ ra" mà "suy ra".

---

## 🎯 Quy Trình 5 Bước Thiết Kế Schema

### BƯỚC 1: Hiểu Bài Toán (What do we need to do?)

**Đọc yêu cầu từ `timeline_checklist/w3.md`:**

```
"Index 15 tài liệu và tìm đoạn liên quan, 
chỉ trong dự án được phép"
```

**Dịch sang hành động cụ thể:**
- ✅ **Lưu trữ**: Lưu 15 documents vào database
- ✅ **Tìm kiếm**: Search theo câu hỏi (semantic search)
- ✅ **Phân quyền**: Project ALPHA không thấy BETA/GAMMA

**Câu hỏi đầu tiên:**
> Cần lưu **GÌ** vào database để làm được 3 việc trên?

---

### BƯỚC 2: Phân Tích Dữ Liệu Đầu Vào (What data do we have?)

**Mở file `data/documents/manifest.json`:**

```json
{
  "doc_id": "REQ-01",
  "project_id": "ALPHA",
  "category": "requirements",
  "title": "Alpha – Scope and acceptance",
  "path": "data/documents/REQ-01_alpha_scope_and_acceptance.md",
  "uat": "2026-11-20",
  "release": "2026-12-03",
  "risk": "external identity service availability",
  "owner": "Linh Nguyen"
}
```

**Hỏi từng trường: "Có cần lưu vào DB không?"**

| Trường | Cần lưu? | Lý do / Không lý do |
|--------|----------|---------------------|
| `doc_id` | ✅ **CÓ** | Để biết chunk từ doc nào (eval cần so sánh `relevant_doc_ids`) |
| `project_id` | ✅ **CÓ** | Filter "chỉ ALPHA" (security requirement) |
| `path` | ✅ **CÓ** | Trace nguồn gốc chunk (yêu cầu: "source/offset") |
| `title` | ❌ Không | Không dùng trong search/eval, có thể join sau |
| `category` | ❌ Không | Không có trong yêu cầu W3 |
| `uat`, `release`, `risk` | ❌ Không | Metadata của doc, không cần lưu ở chunk level |
| `owner` | ❌ Không | Không dùng trong retrieval |

**Kết quả Bước 2:**
```sql
doc_id VARCHAR(50)      -- REQ-01, TEC-02, PM-03...
project_id VARCHAR(50)  -- ALPHA, BETA, GAMMA
source_path TEXT        -- data/documents/REQ-01_...
```

---

### BƯỚC 3: Phân Tích Output Cần Trả Về (What do we need to return?)

#### 3.1. Yêu cầu từ Endpoint

**Checklist W3:**
```
"Response: top-5 chunk kèm doc_id + metadata 
(ít nhất project_id, nguồn/offset hoặc path)"
```

#### 3.2. Yêu cầu từ Evaluation

**File `data/evaluation/retrieval_gold.json`:**
```json
{
  "query_id": "RET-01",
  "project_id": "ALPHA",
  "question": "What is the UAT sign-off date for Project Alpha?",
  "relevant_doc_ids": ["REQ-01"],
  "expected_fact": "2026-11-20"
}
```

**Script eval sẽ:**
1. Gọi search với `question` và `project_id`
2. Lấy `doc_id` từ kết quả
3. So sánh `retrieved_doc_ids` vs `relevant_doc_ids`
4. Tính Recall@5

#### 3.3. Map Output → Cột DB

**Để trả về response này, DB cần có gì?**

| Cần trả về | Cột trong DB | Giải thích |
|------------|--------------|------------|
| "top-5 **chunk**" | `text` | Nội dung đoạn văn (để hiển thị) |
| "kèm **doc_id**" | `doc_id` | Để eval so sánh (đã có từ Bước 2) |
| "metadata: **project_id**" | `project_id` | Verify không leak (đã có) |
| "metadata: **nguồn**" | `source_path` | Trace nguồn (đã có) |
| "**top-5**" (sort) | `embedding` | Tính similarity để sort |

**Kết quả Bước 3:**
```sql
text TEXT               -- Nội dung chunk
embedding vector(1536)  -- Để tính similarity
```

---

### BƯỚC 4: Hiểu Cách Vector Search Hoạt Động (How does it work?)

#### 4.1. Semantic Search Flow

```
[Bước A] User hỏi
   "What is the UAT date for ALPHA?"

[Bước B] Chuyển câu hỏi thành vector (embedding)
   OpenAI API: text → [0.123, -0.456, 0.789, ..., 0.234]
   (1536 số thực)

[Bước C] So sánh với embeddings của chunks trong DB
   Chunk 1: similarity = 0.95  ← Giống nhất
   Chunk 2: similarity = 0.87
   Chunk 3: similarity = 0.12
   ...

[Bước D] Sắp xếp theo similarity, lấy top-5
   → Return: Chunk 1, Chunk 2, Chunk 15, Chunk 7, Chunk 3
```

#### 4.2. Công Thức Similarity

**Cosine Similarity:**
```
similarity = 1 - cosine_distance
           = 1 - (embedding <=> query_embedding)
```

pgvector operator: `<=>` = cosine distance

#### 4.3. Yêu Cầu Technical

**Để search nhanh trên vector:**
- ✅ Lưu `embedding` với kiểu `vector(N)` (pgvector extension)
- ✅ Dimension `N` phụ thuộc model:
  - `text-embedding-ada-002` → 1536
  - `text-embedding-3-small` → 512 hoặc 1536
  - `text-embedding-3-large` → 3072
- ✅ Index `ivfflat` để search không phải scan toàn bộ table

**Kết quả Bước 4:**
```sql
embedding vector(1536) NOT NULL

CREATE INDEX idx_embedding_cosine 
ON document_chunks 
USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 100);
```

**Trade-off: Cosine vs L2 distance**
- **Cosine**: tốt khi embeddings đã normalized (OpenAI embeddings)
- **L2**: tốt khi magnitude quan trọng
- Chọn: **Cosine** (phổ biến cho semantic search)

---

### BƯỚC 5: Xử Lý Edge Cases (What can go wrong?)

#### Edge Case 1: Document dài → Nhiều chunks

**Vấn đề:**
```
Doc "REQ-01" = 2000 tokens
Chunk size = 600 tokens
→ Chia thành 3 chunks

Chunk 1: "Project Alpha scope includes..."
Chunk 2: "The UAT sign-off date is..."
Chunk 3: "External identity service..."
```

**Câu hỏi:** Làm sao biết 3 chunks này từ cùng 1 doc?

**Giải pháp:** Thêm `chunk_index`
```sql
doc_id = "REQ-01", chunk_index = 0  → Chunk đầu tiên
doc_id = "REQ-01", chunk_index = 1  → Chunk thứ hai
doc_id = "REQ-01", chunk_index = 2  → Chunk thứ ba
```

#### Edge Case 2: Chạy Ingest nhiều lần

**Vấn đề:**
```
Lần 1: python ingest.py → Insert 15 docs (OK)
Lần 2: python ingest.py → Insert thêm 15 docs? (Duplicate!)
```

**Giải pháp:** Constraint `UNIQUE`
```sql
CONSTRAINT unique_chunk UNIQUE (doc_id, chunk_index)

-- Khi insert duplicate:
-- ❌ Lỗi: duplicate key value violates unique constraint
-- ✅ Code handle: ON CONFLICT DO NOTHING hoặc DO UPDATE
```

**Implementation trong ingest.py:**
```python
# Option 1: Clear trước khi ingest
if clear_existing:
    conn.execute("DELETE FROM document_chunks")

# Option 2: Upsert
INSERT INTO document_chunks (...)
VALUES (...)
ON CONFLICT (doc_id, chunk_index) DO NOTHING
```

#### Edge Case 3: Security Filter Performance

**Vấn đề:**
```sql
-- Query không tối ưu
SELECT ... FROM document_chunks
WHERE project_id = 'ALPHA'
ORDER BY embedding <=> query_vector
LIMIT 5;

→ Nếu không có index trên project_id:
   Scan toàn bộ 50+ chunks → Chậm
```

**Yêu cầu W3:**
```
"Filter project_id ngay trong câu SQL, 
không lấy top-k rồi lọc sau"
```

**Giải pháp:** Index trên `project_id`
```sql
CREATE INDEX idx_project_id 
ON document_chunks(project_id);

-- Query optimizer sẽ:
-- 1. Filter project_id trước (fast B-tree scan)
-- 2. Vector search trên subset nhỏ
```

#### Edge Case 4: Audit & Debug

**Vấn đề:** Khi eval fail, cần biết:
- Chunk được tạo lúc nào?
- Version ingest nào?
- Primary key để debug

**Giải pháp:**
```sql
id SERIAL PRIMARY KEY           -- Auto-increment unique ID
created_at TIMESTAMP DEFAULT NOW()  -- Audit trail
```

---

## 📋 Schema Cuối Cùng (Final Schema)

### Schema SQL

```sql
-- Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- Create chunks table
CREATE TABLE IF NOT EXISTS document_chunks (
    -- [1] Identity & Primary Key
    id SERIAL PRIMARY KEY,
    
    -- [2] Document Identity (từ manifest.json)
    doc_id VARCHAR(50) NOT NULL,        -- REQ-01, TEC-02, PM-03...
    project_id VARCHAR(50) NOT NULL,    -- ALPHA, BETA, GAMMA
    
    -- [3] Chunk Identity (edge case: multi-chunk doc)
    chunk_index INTEGER NOT NULL,       -- 0, 1, 2...
    
    -- [4] Content (yêu cầu W3)
    text TEXT NOT NULL,                 -- Nội dung chunk
    
    -- [5] Vector Search (công nghệ RAG)
    embedding vector(1536) NOT NULL,    -- OpenAI embedding
    
    -- [6] Metadata (trace nguồn)
    source_path TEXT,                   -- data/documents/REQ-01...
    
    -- [7] Audit Trail
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- [8] Constraints (edge case: idempotent)
    CONSTRAINT unique_chunk UNIQUE (doc_id, chunk_index)
);

-- [9] Performance Indexes

-- Vector similarity search (cosine distance)
CREATE INDEX IF NOT EXISTS idx_embedding_cosine 
ON document_chunks 
USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 100);

-- Security filter (fast project_id lookup)
CREATE INDEX IF NOT EXISTS idx_project_id 
ON document_chunks(project_id);

-- Composite index (nếu query luôn kết hợp cả 2)
CREATE INDEX IF NOT EXISTS idx_project_embedding 
ON document_chunks(project_id) 
INCLUDE (embedding);
```

### Mapping: Yêu Cầu → Schema

| Nguồn Yêu Cầu | Cột | Kiểu | Lý Do |
|---------------|-----|------|-------|
| W3 checklist: "text" | `text` | TEXT | Nội dung chunk |
| W3 checklist: "embedding" | `embedding` | vector(1536) | Vector search |
| W3 checklist: "doc_id" | `doc_id` | VARCHAR(50) | Identity document |
| W3 checklist: "project_id" | `project_id` | VARCHAR(50) | Security filter |
| W3 checklist: "source/offset" | `source_path` | TEXT | Trace nguồn |
| Manifest.json structure | `doc_id`, `project_id` | - | Từ dữ liệu có sẵn |
| Eval: `relevant_doc_ids` | `doc_id` | - | So sánh kết quả |
| Edge: multi-chunk doc | `chunk_index` | INTEGER | Thứ tự chunk |
| Edge: idempotent | `UNIQUE(doc_id, chunk_index)` | CONSTRAINT | Không duplicate |
| Edge: debug | `id`, `created_at` | SERIAL, TIMESTAMP | Audit trail |
| Performance: vector | `idx_embedding_cosine` | INDEX | Fast similarity |
| Performance: filter | `idx_project_id` | INDEX | Fast WHERE |

---

## 🔄 Quy Trình Tổng Hợp

```
┌──────────────────────────────────────────┐
│  YÊU CẦU BUSINESS                        │
│  "Index docs, search, filter by project" │
└───────────────┬──────────────────────────┘
                ↓
┌──────────────────────────────────────────┐
│  PHÂN TÍCH ĐẦU VÀO (manifest.json)       │
│  → doc_id, project_id, path              │
└───────────────┬──────────────────────────┘
                ↓
┌──────────────────────────────────────────┐
│  PHÂN TÍCH ĐẦU RA (eval, endpoint spec)  │
│  → text, embedding, similarity           │
└───────────────┬──────────────────────────┘
                ↓
┌──────────────────────────────────────────┐
│  HIỂU CÔNG NGHỆ (vector search)          │
│  → vector(1536), ivfflat index           │
└───────────────┬──────────────────────────┘
                ↓
┌──────────────────────────────────────────┐
│  XỬ LÝ EDGE CASES                        │
│  → chunk_index, constraints, indexes     │
└───────────────┬──────────────────────────┘
                ↓
┌──────────────────────────────────────────┐
│  SCHEMA CUỐI CÙNG                        │
│  CREATE TABLE document_chunks (...)      │
└──────────────────────────────────────────┘
```

---

## 💡 So Sánh Với Hệ Thống Thực Tế

### Ví dụ: E-commerce Product Search

| Bước | E-commerce | RAG (W3) |
|------|-----------|----------|
| **Yêu cầu** | Lưu sản phẩm, tìm kiếm, lọc danh mục | Lưu docs, search, lọc project |
| **Identity** | `product_id` (SKU-123) | `doc_id` (REQ-01) |
| **Phân loại** | `category_id` (Electronics) | `project_id` (ALPHA) |
| **Nội dung** | `name`, `description` | `text` |
| **Search** | Full-text search index | Vector embedding + ivfflat |
| **Trace** | `created_by`, `updated_at` | `source_path`, `created_at` |
| **Edge case** | `UNIQUE(sku)` | `UNIQUE(doc_id, chunk_index)` |
| **Filter perf** | INDEX on `category_id` | INDEX on `project_id` |

### Ví dụ: Blog Post System

```sql
-- Blog posts (tương tự docs)
CREATE TABLE blog_posts (
    id SERIAL PRIMARY KEY,
    post_id VARCHAR(50),        -- Giống doc_id
    author_id VARCHAR(50),      -- Giống project_id (phân quyền)
    title TEXT,
    content TEXT,               -- Giống text
    content_embedding vector(1536),  -- Giống embedding
    published_at TIMESTAMP,
    UNIQUE(post_id)
);

-- Tìm bài viết tương tự (semantic search)
SELECT title, content
FROM blog_posts
WHERE author_id = 'author_123'  -- Filter (giống project_id)
ORDER BY content_embedding <=> query_vector
LIMIT 5;
```

---

## ✅ Checklist: Khi Nào Schema "Đúng"?

### Must-have (Bắt buộc)
- [ ] Đáp ứng **tất cả yêu cầu** từ checklist W3
- [ ] Chứa **tất cả trường** từ manifest cần thiết
- [ ] Có thể **trả về response** theo spec endpoint
- [ ] **Pass evaluation**: Recall@5 có tính được không?
- [ ] **Pass security test**: Filter cross-project có work không?

### Should-have (Nên có)
- [ ] Handle **edge cases** (multi-chunk, duplicate, audit)
- [ ] **Performance indexes** (vector, project_id)
- [ ] **Constraints** đúng (UNIQUE, NOT NULL)
- [ ] Có **trace/debug** fields (created_at, source_path)

### Nice-to-have (Tốt nếu có)
- [ ] Comments trong SQL giải thích từng phần
- [ ] Version/migration tracking
- [ ] Soft delete (deleted_at) thay vì hard delete

---

## 🎓 Bài Học Quan Trọng

### ❌ SAI: "Nghĩ ra" schema
```
"Hmm... cần gì nhỉ? 
Có lẽ cần id, text, embedding... 
À thêm cả metadata..."
```
→ **Thiếu logic, dễ quên requirements**

### ✅ ĐÚNG: "Suy ra" schema
```
1. Đọc yêu cầu → biết phải làm gì
2. Nhìn data → biết có gì
3. Nhìn output → biết cần gì
4. Hiểu tech → biết lưu thế nào
5. Edge cases → bảo vệ gì
```
→ **Có lý do cho mọi quyết định**

### Nguyên Tắc Vàng
> **"Mọi cột trong schema đều phải trả lời được câu hỏi: 
> Cột này từ đâu? Dùng để làm gì?"**

---

## 📚 Tài Liệu Tham Khảo

### W3 Requirements
- `timeline_checklist/w3.md` - Yêu cầu chi tiết
- `data/documents/manifest.json` - Cấu trúc dữ liệu
- `data/evaluation/retrieval_gold.json` - Evaluation spec

### Technical Docs
- pgvector: https://github.com/pgvector/pgvector
- OpenAI Embeddings: https://platform.openai.com/docs/guides/embeddings
- DeepLearning.AI - Vector Databases course

### Best Practices
- Database normalization (khi nào tách table)
- Index strategies (B-tree vs ivfflat)
- Constraint design (UNIQUE, CHECK, FK)

---

## 🚀 Next Steps

Sau khi hiểu schema design:

1. **Implement schema**: Tạo file `app/rag/schema.sql`
2. **Write migration**: Script `app/rag/init_db.py`
3. **Test schema**: Insert dummy data, verify constraints
4. **Build ingest**: Pipeline để populate table
5. **Verify**: Count docs, check indexes

---

**File này giải thích:** Quy trình suy luận từ requirements → schema  
**File khác:** `w3_implementation_steps.md` - Hướng dẫn code chi tiết từng bước