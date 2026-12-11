# W3 Step-by-Step Implementation Guide

**Mục tiêu**: Xây dựng RAG system với pgvector để search 15 documents, đạt Recall@5 ≥ 80%, 0 cross-project leak.

**Thời gian ước tính**: 2-3 giờ

**Prerequisites**: 
- Python 3.11+
- Docker Desktop running
- Git branch w3 đã có
- OpenAI API key

---

## 📋 OVERVIEW - 9 BƯỚC CHÍNH

```
[0] Setup môi trường (5 phút)
     ↓
[1] Database Schema (10 phút)
     ↓
[2] Ingestion Pipeline (30 phút)
     ↓
[3] Retriever (20 phút)
     ↓
[4] FastAPI Endpoint (15 phút)
     ↓
[5] Evaluation Script (20 phút)
     ↓
[6] Tests (15 phút)
     ↓
[7] Documentation (10 phút)
     ↓
[8] Pre-submit Check (5 phút)
     ↓
[9] Create PR (10 phút)
```

---

## ✅ BƯỚC 0: Setup Môi Trường (5 phút)

### 0.1. Kiểm tra branch
```bash
# Terminal command
git status
git branch

# Expected output:
# * w3
#   main
#   w2
```

**Checklist:**
- [ ] Đang ở branch w3
- [ ] Working tree clean (hoặc chỉ có untracked files)

---

### 0.2. Start Docker PostgreSQL
```bash
# Start database
docker compose up -d db

# Verify container running
docker ps

# Expected output:
# CONTAINER ID   IMAGE                    STATUS
# abc123def456   pgvector/pgvector:pg16   Up 2 seconds   127.0.0.1:5432->5432/tcp
```

**Nếu lỗi "port 5432 already in use":**
```bash
# Check service đang dùng port
sudo lsof -i :5432
# Kill process hoặc stop PostgreSQL local
sudo systemctl stop postgresql
```

**Checklist:**
- [ ] Container status = Up
- [ ] Port 5432 accessible

---

### 0.3. Kiểm tra biến môi trường
```bash
# Check .env file
cat .env

# Phải có các dòng:
# OPENAI_API_KEY=sk-...
# OPENAI_BASE_URL=https://api.openai.com/v1
# DATABASE_URL=postgresql://training:training@localhost:5432/aibootcamp
```

**Nếu thiếu:**
```bash
cp .env.example .env
# Sau đó edit .env, điền OPENAI_API_KEY
```

**Checklist:**
- [ ] File .env tồn tại
- [ ] OPENAI_API_KEY có giá trị
- [ ] DATABASE_URL đúng format

---

### 0.4. Chốt embedding model
```bash
# Thêm vào .env
echo "EMBEDDING_MODEL=text-embedding-3-small" >> .env
echo "EMBEDDING_DIMENSION=1536" >> .env
```

**Trade-off: Chọn model nào?**

| Model | Dimension | Cost/1M tokens | Quality | Chọn |
|-------|-----------|----------------|---------|------|
| text-embedding-ada-002 | 1536 | $0.10 | Good | ✅ Stable |
| text-embedding-3-small | 512/1536 | $0.02 | Good | ✅ Cheap |
| text-embedding-3-large | 3072 | $0.13 | Best | ❌ Overkill cho 15 docs |

**Quyết định:** `text-embedding-3-small` với dimension 1536 (balance cost/quality)

**Checklist:**
- [ ] EMBEDDING_MODEL trong .env
- [ ] EMBEDDING_DIMENSION trong .env

---

### 0.5. Test database connection
```bash
# Test connect
docker exec -it ai-delivery-assistant-db-1 psql -U training -d aibootcamp -c "SELECT version();"

# Expected: PostgreSQL 16.x (pgvector extension)
```

**Nếu lỗi "connection refused":**
```bash
# Check container logs
docker logs $(docker ps -q --filter ancestor=pgvector/pgvector:pg16)
```

**Checklist:**
- [ ] psql connect thành công
- [ ] Thấy PostgreSQL version

---

## ✅ BƯỚC 1: Database Schema (10 phút)

### 1.1. Tạo thư mục structure
```bash
# Tạo thư mục app/rag
mkdir -p app/rag
touch app/rag/__init__.py
```

---

### 1.2. Tạo file schema.sql
```bash
# Tạo file
touch app/rag/schema.sql
```

**Mở editor và paste nội dung:**

```sql
-- Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- Create document chunks table
CREATE TABLE IF NOT EXISTS document_chunks (
    -- Identity
    id SERIAL PRIMARY KEY,
    
    -- Document metadata (from manifest.json)
    doc_id VARCHAR(50) NOT NULL,
    project_id VARCHAR(50) NOT NULL,
    
    -- Chunk metadata
    chunk_index INTEGER NOT NULL DEFAULT 0,
    
    -- Content
    text TEXT NOT NULL,
    embedding vector(1536) NOT NULL,
    
    -- Trace
    source_path TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- Constraints
    CONSTRAINT unique_chunk UNIQUE (doc_id, chunk_index)
);

-- Index for vector similarity search (cosine distance)
CREATE INDEX IF NOT EXISTS idx_embedding_cosine 
ON document_chunks 
USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 100);

-- Index for project filtering (security)
CREATE INDEX IF NOT EXISTS idx_project_id 
ON document_chunks(project_id);

-- Composite index for combined query
CREATE INDEX IF NOT EXISTS idx_project_doc
ON document_chunks(project_id, doc_id);
```

**Giải thích từng phần:**
- `vector(1536)`: pgvector type, 1536 dimensions cho text-embedding-3-small
- `ivfflat`: index type cho approximate nearest neighbor search
- `vector_cosine_ops`: sử dụng cosine distance (tốt cho normalized embeddings)
- `lists = 100`: số clusters cho ivfflat (rule of thumb: rows/1000)

**Checklist:**
- [ ] File `app/rag/schema.sql` created
- [ ] Syntax check: `cat app/rag/schema.sql` không lỗi

---

### 1.3. Tạo init_db.py script
```bash
touch app/rag/init_db.py
```

**Paste nội dung:**

```python
"""
Initialize database schema for RAG system
Run: python app/rag/init_db.py
"""
import os
import sys
from pathlib import Path
import psycopg

# Add project root to path
root = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(root))

def init_database():
    """Initialize pgvector schema"""
    # Load environment
    from dotenv import load_dotenv
    load_dotenv(root / ".env")
    
    db_url = os.environ.get("DATABASE_URL")
    if not db_url:
        print("❌ DATABASE_URL not found in .env")
        sys.exit(1)
    
    schema_file = Path(__file__).parent / "schema.sql"
    if not schema_file.exists():
        print(f"❌ Schema file not found: {schema_file}")
        sys.exit(1)
    
    print(f"📂 Reading schema from: {schema_file}")
    schema_sql = schema_file.read_text()
    
    print(f"🔗 Connecting to: {db_url.split('@')[1]}")  # Hide password
    
    try:
        with psycopg.connect(db_url) as conn:
            with conn.cursor() as cur:
                # Execute schema
                cur.execute(schema_sql)
                conn.commit()
                
                # Verify table created
                cur.execute("""
                    SELECT table_name 
                    FROM information_schema.tables 
                    WHERE table_name = 'document_chunks'
                """)
                result = cur.fetchone()
                
                if result:
                    print("✅ Table 'document_chunks' created")
                    
                    # Check indexes
                    cur.execute("""
                        SELECT indexname 
                        FROM pg_indexes 
                        WHERE tablename = 'document_chunks'
                    """)
                    indexes = cur.fetchall()
                    print(f"✅ Created {len(indexes)} indexes:")
                    for idx in indexes:
                        print(f"   - {idx[0]}")
                else:
                    print("⚠️  Table not found after creation")
                    
    except Exception as e:
        print(f"❌ Database error: {e}")
        sys.exit(1)
    
    print("🎉 Database schema initialized successfully!")

if __name__ == "__main__":
    init_database()
```

**Checklist:**
- [ ] File `app/rag/init_db.py` created

---

### 1.4. Chạy database initialization
```bash
# Run init script
python app/rag/init_db.py

# Expected output:
# 📂 Reading schema from: .../app/rag/schema.sql
# 🔗 Connecting to: localhost:5432/aibootcamp
# ✅ Table 'document_chunks' created
# ✅ Created 4 indexes:
#    - document_chunks_pkey
#    - unique_chunk
#    - idx_embedding_cosine
#    - idx_project_id
# 🎉 Database schema initialized successfully!
```

**Checklist:**
- [ ] Script chạy không lỗi
- [ ] Table created message
- [ ] Indexes created

---

### 1.5. Verify trong database
```bash
# Check table structure
docker exec -it ai-delivery-assistant-db-1 psql -U training -d aibootcamp -c "\d document_chunks"

# Expected output:
#                Table "public.document_chunks"
#    Column    |            Type             | Nullable
# -------------+-----------------------------+----------
#  id          | integer                     | not null
#  doc_id      | character varying(50)       | not null
#  project_id  | character varying(50)       | not null
#  chunk_index | integer                     | not null
#  text        | text                        | not null
#  embedding   | vector(1536)                | not null
#  source_path | text                        |
#  created_at  | timestamp without time zone |

# Check row count (should be 0)
docker exec -it ai-delivery-assistant-db-1 psql -U training -d aibootcamp -c  "SELECT COUNT(*) FROM document_chunks;"

# Expected: 0
```

**Checklist:**
- [ ] Table structure correct
- [ ] embedding type = vector(1536)
- [ ] Count = 0 (empty table)

---

## ✅ BƯỚC 2: Ingestion Pipeline (30 phút)

### 2.1. Tạo chunker.py
```bash
touch app/rag/chunker.py
```

**Paste nội dung:**

```python
"""
Text chunking utilities
"""
import tiktoken

def count_tokens(text: str, encoding_name: str = "cl100k_base") -> int:
    """
    Count tokens in text

    Args:
        text: Text to count tokens for
        encoding_name: tiktoken encoding name (default: cl100k_base, used by OpenAI embeddings)

    Returns:
        Number of tokens
    """
    encoding = tiktoken.get_encoding(encoding_name)
    return len(encoding.encode(text))

def chunk_text(
    text: str, 
    max_tokens: int = 600, 
    overlap_tokens: int = 100,
    encoding_name: str = "cl100k_base"
) -> list[str]:
    """
    Chunk text into smaller pieces with overlap
    
    Args:
        text: Text to chunk
        max_tokens: Maximum tokens per chunk
        overlap_tokens: Overlap between chunks
        encoding_name: tiktoken encoding name (cl100k_base for OpenAI embeddings)
    
    Returns:
        List of text chunks
    
    Trade-offs:
    - 600 tokens: balance context vs granularity
    - 100 overlap: preserve context between chunks
    - For W3 docs (~400 tokens): usually 1 chunk per doc
    - cl100k_base: same encoding as GPT-4 and text-embedding-3-*
    """
    encoding = tiktoken.get_encoding(encoding_name)
    tokens = encoding.encode(text)
    
    # If text is short, return as single chunk
    if len(tokens) <= max_tokens:
        return [text]
    
    chunks = []
    start = 0
    
    while start < len(tokens):
        # Get chunk tokens
        end = start + max_tokens
        chunk_tokens = tokens[start:end]
        
        # Decode back to text
        chunk_str = encoding.decode(chunk_tokens)
        chunks.append(chunk_str)
        
        # Move to next chunk with overlap
        start = end - overlap_tokens
        
        # Prevent infinite loop
        if start >= len(tokens):
            break
    
    return chunks

def chunk_document(
    doc_text: str,
    doc_id: str,  # noqa: ARG001 - kept for API consistency
    max_tokens: int = 600
) -> list[dict]:
    """
    Chunk a document and prepare for insertion

    Args:
        doc_text: Document text to chunk
        doc_id: Document ID (for reference, not used in chunking)
        max_tokens: Maximum tokens per chunk

    Returns:
        List of dicts with: text, chunk_index, token_count
    """
    chunks = chunk_text(doc_text, max_tokens=max_tokens)
    
    return [
        {
            "text": chunk,
            "chunk_index": i,
            "token_count": count_tokens(chunk)
        }
        for i, chunk in enumerate(chunks)
    ]
```

**Checklist:**
- [ ] File `app/rag/chunker.py` created

---

### 2.2. Test chunker
```bash
# Test trong Python REPL
python3 << 'EOF'
from app.rag.chunker import chunk_text, count_tokens

# Test short text
text = "This is a short document."
chunks = chunk_text(text, max_tokens=600)
print(f"Short text: {len(chunks)} chunk(s)")
assert len(chunks) == 1

# Test long text
long_text = "word " * 1000  # ~1000 tokens
chunks = chunk_text(long_text, max_tokens=600, overlap_tokens=100)
print(f"Long text: {len(chunks)} chunk(s)")
assert len(chunks) > 1

print("✅ Chunker tests passed")
EOF
```

**Expected output:**
```
Short text: 1 chunk(s)
Long text: 2 chunk(s)
✅ Chunker tests passed
```

**Checklist:**
- [ ] Test passed

---

### 2.3. Tạo ingest.py
```bash
touch app/rag/ingest.py
```

**Paste nội dung:**

```python
"""
Document ingestion pipeline
Run: python app/rag/ingest.py
"""
import json
import os
import sys
from pathlib import Path
import psycopg
from openai import OpenAI
from dotenv import load_dotenv

# Setup paths
ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from app.rag.chunker import chunk_document

# Config
MANIFEST = ROOT / "data/documents/manifest.json"
DOCS_DIR = ROOT / "data/documents"

def load_manifest():
    """Load document manifest"""
    return json.loads(MANIFEST.read_text(encoding="utf-8"))

def read_document(path: str) -> str:
    """Read document content"""
    full_path = ROOT / path
    return full_path.read_text(encoding="utf-8")

def get_embedding(text: str, client: OpenAI, model: str) -> list[float]:
    """Get embedding from OpenAI API"""
    try:
        response = client.embeddings.create(
            model=model,
            input=text
        )
        return response.data[0].embedding
    except Exception as e:
        print(f"❌ Embedding API error: {e}")
        raise

def ingest_documents(clear_existing: bool = False):
    """
    Ingest all documents from manifest into pgvector
    
    Steps:
    1. Load manifest (15 docs)
    2. Optionally clear existing data
    3. For each doc:
       - Read file
       - Chunk text
       - Get embeddings
       - Insert to DB
    4. Verify: 15 distinct doc_ids
    """
    # Setup
    db_url = os.environ["DATABASE_URL"]
    api_key = os.environ["OPENAI_API_KEY"]
    base_url = os.environ["OPENAI_BASE_URL"]
    model = os.environ["EMBEDDING_MODEL"]
    
    client = OpenAI(api_key=api_key, base_url=base_url)
    
    print("📂 Loading manifest...")
    docs = load_manifest()
    print(f"   Found {len(docs)} documents")
    
    with psycopg.connect(db_url) as conn:
        with conn.cursor() as cur:
            # Clear existing data if requested
            if clear_existing:
                print("🗑️  Clearing existing chunks...")
                cur.execute("DELETE FROM document_chunks")
                conn.commit()
                print("   Cleared")
            
            # Process each document
            total_chunks = 0
            
            for doc in docs:
                doc_id = doc["doc_id"]
                project_id = doc["project_id"]
                path = doc["path"]
                
                print(f"\n📄 Processing {doc_id} ({project_id})...")
                
                # Read document
                try:
                    content = read_document(path)
                    print(f"   Read {len(content)} chars")
                except Exception as e:
                    print(f"   ❌ Failed to read: {e}")
                    continue
                
                # Chunk document
                chunks = chunk_document(content, doc_id, max_tokens=600)
                print(f"   Chunked into {len(chunks)} chunk(s)")
                
                # Process each chunk
                for chunk_data in chunks:
                    chunk_text = chunk_data["text"]
                    chunk_index = chunk_data["chunk_index"]
                    
                    # Get embedding
                    try:
                        embedding = get_embedding(chunk_text, client, model)
                        print(f"   ✅ Chunk {chunk_index}: embedded ({len(embedding)} dims)")
                    except Exception as e:
                        print(f"   ❌ Chunk {chunk_index}: embedding failed")
                        continue
                    
                    # Insert to DB
                    try:
                        cur.execute("""
                            INSERT INTO document_chunks 
                            (doc_id, project_id, chunk_index, text, embedding, source_path)
                            VALUES (%s, %s, %s, %s, %s, %s)
                            ON CONFLICT (doc_id, chunk_index) DO NOTHING
                        """, (
                            doc_id,
                            project_id,
                            chunk_index,
                            chunk_text,
                            embedding,
                            path
                        ))
                        conn.commit()
                        total_chunks += 1
                    except Exception as e:
                        print(f"   ❌ Insert failed: {e}")
                        conn.rollback()
            
            # Verify
            print("\n📊 Verification:")
            cur.execute("SELECT COUNT(DISTINCT doc_id) FROM document_chunks")
            doc_count = cur.fetchone()[0]
            print(f"   Documents indexed: {doc_count}/15")
            
            cur.execute("SELECT COUNT(*) FROM document_chunks")
            chunk_count = cur.fetchone()[0]
            print(f"   Total chunks: {chunk_count}")
            
            cur.execute("""
                SELECT project_id, COUNT(DISTINCT doc_id) as docs, COUNT(*) as chunks
                FROM document_chunks
                GROUP BY project_id
                ORDER BY project_id
            """)
            for row in cur.fetchall():
                print(f"   {row[0]}: {row[1]} docs, {row[2]} chunks")
            
            if doc_count == 15:
                print("\n🎉 Ingestion completed successfully!")
            else:
                print(f"\n⚠️  Expected 15 docs, got {doc_count}")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--clear", action="store_true", help="Clear existing data")
    args = parser.parse_args()
    
    ingest_documents(clear_existing=args.clear)
```

**Checklist:**
- [ ] File `app/rag/ingest.py` created

---

### 2.4. Chạy ingestion
```bash
# Run với clear flag (lần đầu hoặc re-ingest)
python app/rag/ingest.py --clear

# Expected output (mỗi doc):
# 📄 Processing REQ-01 (ALPHA)...
#    Read 495 chars
#    Chunked into 1 chunk(s)
#    ✅ Chunk 0: embedded (1536 dims)
# 
# ... (15 docs)
#
# 📊 Verification:
#    Documents indexed: 15/15
#    Total chunks: 15
#    ALPHA: 5 docs, 5 chunks
#    BETA: 5 docs, 5 chunks
#    GAMMA: 5 docs, 5 chunks
#
# 🎉 Ingestion completed successfully!
```

**Thời gian chạy:** ~30 giây (15 docs × ~2s/embedding call)

**Nếu lỗi "OpenAI API error":**
- Check OPENAI_API_KEY trong .env
- Check OPENAI_BASE_URL
- Check quota/billing

**Checklist:**
- [ ] Script chạy thành công
- [ ] 15/15 documents indexed
- [ ] Mỗi project có 5 docs

---

### 2.5. Verify dữ liệu trong DB
```bash
# Check sample data
docker exec ai-delivery-assistant-db-1 psql -U training -d aibootcamp -c "
SELECT doc_id, project_id, chunk_index, 
       LEFT(text, 60) as text_preview,
       LENGTH(text) as text_len
FROM document_chunks
ORDER BY project_id, doc_id
LIMIT 5;
"

# Expected output:
#  doc_id  | project_id | chunk_index |               text_preview                | text_len
# ---------+------------+-------------+-------------------------------------------+----------
#  PM-03   | ALPHA      |           0 | # Alpha – Sprint goals...                 |      466
#  REQ-01  | ALPHA      |           0 | # Alpha – Scope and acceptance...         |      493
#  ...
```

**Checklist:**
- [ ] Data exists
- [ ] embedding_dim = 1536
- [ ] text có nội dung

---

## ✅ BƯỚC 3: Retriever (20 phút)

### 3.1. Tạo retriever.py
```bash
touch app/rag/retriever.py
```

**Paste nội dung:**

```python
"""
Vector similarity search with project isolation
"""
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
    
    Args:
        query: Search query
        project_id: ALPHA, BETA, or GAMMA
        top_k: Number of results (default 5 for Recall@5)
    
    Returns:
        List of dicts with: doc_id, text, similarity, source_path, project_id
    
    Security: Filters project_id IN SQL WHERE clause (not after fetch)
    """
    # Setup
    db_url = os.environ["DATABASE_URL"]
    api_key = os.environ["OPENAI_API_KEY"]
    base_url = os.environ["OPENAI_BASE_URL"]
    model = os.environ["EMBEDDING_MODEL"]
    
    client = OpenAI(api_key=api_key, base_url=base_url)
    
    # Get query embedding
    try:
        response = client.embeddings.create(
            model=model,
            input=query
        )
        query_embedding = response.data[0].embedding
    except Exception as e:
        raise RuntimeError(f"Failed to get query embedding: {e}")
    
    # Search in database with project filter
    # CRITICAL: WHERE project_id = %s BEFORE vector search
    sql = """
        SELECT 
            doc_id,
            text,
            source_path,
            project_id,
            chunk_index,
            1 - (embedding <=> %s::vector) as similarity
        FROM document_chunks
        WHERE project_id = %s
        ORDER BY embedding <=> %s::vector
        LIMIT %s;
    """
    
    try:
        with psycopg.connect(db_url) as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (
                    query_embedding,  # For similarity calculation
                    project_id,       # Filter: WHERE project_id = ...
                    query_embedding,  # For ORDER BY
                    top_k
                ))
                rows = cur.fetchall()
    except Exception as e:
        raise RuntimeError(f"Database query failed: {e}")
    
    # Format results
    results = []
    for row in rows:
        results.append({
            "doc_id": row[0],
            "text": row[1],
            "source_path": row[2],
            "project_id": row[3],
            "chunk_index": row[4],
            "similarity": float(row[5])
        })
    
    return results
```

**Giải thích SQL:**
```sql
-- 1. Tính similarity: 1 - cosine_distance
1 - (embedding <=> %s::vector) as similarity

-- 2. WHERE project_id: FILTER TRƯỚC (security critical)
WHERE project_id = %s

-- 3. ORDER BY: sort by distance (nhỏ hơn = giống hơn)
ORDER BY embedding <=> %s::vector

-- 4. LIMIT: top-k results
LIMIT %s
```

**Checklist:**
- [ ] File `app/rag/retriever.py` created

---

### 3.2. Test retriever manually
```bash
# Test trong Python REPL
python3 << 'EOF'
import os
from dotenv import load_dotenv
load_dotenv()

from app.rag.retriever import search_similar

# Test 1: Search trong ALPHA
print("Test 1: ALPHA search")
results = search_similar("What is the UAT date for ALPHA?", "ALPHA", top_k=5)
print(f"  Found {len(results)} results")
print(f"  Projects: {set(r['project_id'] for r in results)}")
assert len(results) <= 5
assert all(r["project_id"] == "ALPHA" for r in results)
print("  ✅ All results from ALPHA")

# Test 2: Search trong BETA
print("\nTest 2: BETA search")
results = search_similar("release date", "BETA", top_k=3)
print(f"  Found {len(results)} results")
assert all(r["project_id"] == "BETA" for r in results)
print("  ✅ All results from BETA")

# Test 3: Check similarity scores
print("\nTest 3: Similarity scores")
results = search_similar("test", "GAMMA", top_k=5)
for i, r in enumerate(results):
    print(f"  {i+1}. {r['doc_id']}: similarity={r['similarity']:.3f}")
print("  ✅ Results sorted by similarity")

print("\n🎉 All retriever tests passed!")
EOF
```

**Expected output:**
```
Test 1: ALPHA search
  Found 5 results
  Projects: {'ALPHA'}
  ✅ All results from ALPHA

Test 2: BETA search
  Found 3 results
  ✅ All results from BETA

Test 3: Similarity scores
  1. PM-05: similarity=0.845
  2. TEC-04: similarity=0.823
  3. REQ-03: similarity=0.801
  4. PM-02: similarity=0.789
  5. TEC-01: similarity=0.776
  ✅ Results sorted by similarity

🎉 All retriever tests passed!
```

**Checklist:**
- [ ] Test 1 passed (ALPHA isolation)
- [ ] Test 2 passed (BETA isolation)
- [ ] Test 3 passed (sorted by similarity)

---

## ✅ BƯỚC 4: FastAPI Endpoint (15 phút)

### 4.1. Update schemas.py
```bash
# Open app/schemas.py và append:
```

**Thêm vào cuối file:**

```python
# W3: Search schemas
from pydantic import Field

class SearchRequest(BaseModel):
    question: str = Field(min_length=1, description="Search query")
    project_id: str = Field(pattern="^(ALPHA|BETA|GAMMA)$", description="Project to search in")
    top_k: int = Field(default=5, ge=1, le=10, description="Number of results")

class SearchResult(BaseModel):
    doc_id: str
    text: str
    similarity: float
    source_path: str
    project_id: str
    chunk_index: int

class SearchResponse(BaseModel):
    results: list[SearchResult]
    query: str
    project_id: str
    count: int
```

**Checklist:**
- [ ] Schemas added to `app/schemas.py`

---

### 4.2. Update main.py
```bash
# Open app/main.py
```

**Thêm import ở đầu file:**

```python
from app.rag.retriever import search_similar
from app.schemas import SearchRequest, SearchResponse, SearchResult
```

**Thêm endpoint ở cuối file (trước nếu có demo endpoints):**

```python
@app.post("/search", response_model=SearchResponse)
def search_documents(req: SearchRequest):
    """
    Semantic search trong documents của project
    
    - **question**: Câu hỏi tìm kiếm
    - **project_id**: ALPHA, BETA, hoặc GAMMA
    - **top_k**: Số kết quả trả về (default 5, max 10)
    
    Returns:
        Top-K chunks có similarity cao nhất, chỉ từ project được chỉ định
    
    Security:
        Filter project_id trong SQL WHERE clause để đảm bảo không leak cross-project
    """
    try:
        results = search_similar(req.question, req.project_id, req.top_k)
        
        return SearchResponse(
            results=[SearchResult(**r) for r in results],
            query=req.question,
            project_id=req.project_id,
            count=len(results)
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")
```

**Checklist:**
- [ ] Import added
- [ ] Endpoint added

---

### 4.3. Test server
```bash
# Terminal 1: Start server
env $(grep -v '^#' .env | xargs) uvicorn app.main:app --reload --port 8000

# Expected output:
# INFO:     Started server process
# INFO:     Uvicorn running on http://127.0.0.1:8000
```

**Checklist:**
- [ ] Server starts without errors
- [ ] Logs show "Started server"

---

### 4.4. Test OpenAPI docs
```bash
# Open browser
http://localhost:8000/docs

# Should see:
# - POST /analyze-meeting (W2)
# - POST /search (W3 - NEW)
# - GET /demo
```

**Trong Swagger UI:**
1. Click "POST /search"
2. Click "Try it out"
3. Paste request body:
```json
{
  "question": "What is the UAT date for ALPHA?",
  "project_id": "ALPHA",
  "top_k": 5
}
```
4. Click "Execute"

**Expected response:**
```json
{
  "results": [
    {
      "doc_id": "REQ-01",
      "text": "# Project Alpha...",
      "similarity": 0.892,
      "source_path": "data/documents/REQ-01...",
      "project_id": "ALPHA",
      "chunk_index": 0
    },
    ...
  ],
  "query": "What is the UAT date for ALPHA?",
  "project_id": "ALPHA",
  "count": 5
}
```

**Checklist:**
- [ ] /docs page loads
- [ ] /search endpoint visible
- [ ] Test request returns results

---

### 4.5. Test với curl
```bash
# Test ALPHA
curl -X POST http://localhost:8000/search \
  -H 'Content-Type: application/json' \
  -d '{
    "question": "What is the UAT sign-off date for Project Alpha?",
    "project_id": "ALPHA",
    "top_k": 3
  }' | jq '.count'

# Expected: 3

# Test cross-project isolation
curl -X POST http://localhost:8000/search \
  -H 'Content-Type: application/json' \
  -d '{
    "question": "BETA release",
    "project_id": "ALPHA"
  }' | jq '.results[].project_id' | sort -u

# Expected: "ALPHA" only (không có "BETA")
```

**Checklist:**
- [ ] curl returns results
- [ ] Cross-project filter works

---

## ✅ BƯỚC 5: Evaluation Script (20 phút)

### 5.1. Tạo evaluate_retrieval.py
```bash
touch scripts/evaluate_retrieval.py
```

**Paste nội dung:**

```python
"""
Evaluate Recall@5 on retrieval gold set
Run: python scripts/evaluate_retrieval.py
"""
import json
import sys
from pathlib import Path
from dotenv import load_dotenv

# Setup
root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root))
load_dotenv(root / ".env")

from app.rag.retriever import search_similar

# Config
GOLD_FILE = root / "data/evaluation/retrieval_gold.json"
OUTPUT_FILE = root / "evidence/w3/w3_retrieval_eval.json"
GATE_THRESHOLD = 16  # 80% of 20

def evaluate_retrieval():
    """
    Evaluate Recall@5 on 20 gold queries
    
    Hit rule: ANY relevant_doc_id in top-5 retrieved doc_ids
    Pass: ≥ 16/20 (80%)
    """
    print("📂 Loading gold cases...")
    gold_cases = json.loads(GOLD_FILE.read_text(encoding="utf-8"))
    print(f"   Found {len(gold_cases)} queries")
    
    results = []
    hits = 0
    errors = 0
    
    print("\n🔍 Running evaluation...\n")
    
    for case in gold_cases:
        query_id = case["query_id"]
        question = case["question"]
        project_id = case["project_id"]
        relevant_docs = set(case["relevant_doc_ids"])
        
        print(f"{query_id} ({project_id}): {question[:50]}...")
        
        # Search
        try:
            search_results = search_similar(question, project_id, top_k=5)
            retrieved_docs = {r["doc_id"] for r in search_results}
            
            # Check hit: ANY overlap between relevant and retrieved
            hit = bool(relevant_docs & retrieved_docs)
            
            if hit:
                hits += 1
                print(f"  ✅ HIT - Found: {relevant_docs & retrieved_docs}")
            else:
                print(f"  ❌ MISS - Expected: {relevant_docs}, Got: {retrieved_docs}")
            
            results.append({
                "query_id": query_id,
                "question": question,
                "project_id": project_id,
                "relevant_docs": list(relevant_docs),
                "retrieved_docs": list(retrieved_docs),
                "top_doc": search_results[0]["doc_id"] if search_results else None,
                "top_similarity": search_results[0]["similarity"] if search_results else 0.0,
                "hit": hit,
            })
            
        except Exception as e:
            print(f"  ⚠️  ERROR: {e}")
            errors += 1
            results.append({
                "query_id": query_id,
                "question": question,
                "project_id": project_id,
                "relevant_docs": list(relevant_docs),
                "retrieved_docs": [],
                "error": str(e),
                "hit": False,
            })
    
    # Calculate metrics
    total = len(gold_cases)
    recall_at_5 = hits / total if total > 0 else 0.0
    passed = hits >= GATE_THRESHOLD
    
    # Save results
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    output = {
        "total": total,
        "hits": hits,
        "misses": total - hits - errors,
        "errors": errors,
        "recall_at_5": recall_at_5,
        "threshold": GATE_THRESHOLD,
        "pass": passed,
        "results": results
    }
    OUTPUT_FILE.write_text(json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8")
    
    # Print summary
    print("\n" + "="*60)
    print("📊 EVALUATION SUMMARY")
    print("="*60)
    print(f"Total queries:    {total}")
    print(f"Hits:             {hits}")
    print(f"Misses:           {total - hits - errors}")
    print(f"Errors:           {errors}")
    print(f"Recall@5:         {hits}/{total} = {recall_at_5:.1%}")
    print(f"Threshold:        ≥{GATE_THRESHOLD}/{total} ({GATE_THRESHOLD/total:.0%})")
    print(f"Result:           {'✅ PASS' if passed else '❌ FAIL'}")
    print("="*60)
    
    # Print misses
    misses = [r for r in results if not r["hit"] and "error" not in r]
    if misses:
        print(f"\n❌ Missed queries ({len(misses)}):")
        for m in misses:
            print(f"\n  {m['query_id']}: {m['question']}")
            print(f"    Expected: {m['relevant_docs']}")
            print(f"    Got:      {m['retrieved_docs']}")
            if m.get('top_doc'):
                print(f"    Top:      {m['top_doc']} (sim={m['top_similarity']:.3f})")
    
    print(f"\n💾 Results saved to: {OUTPUT_FILE}")
    
    # Exit code for CI
    sys.exit(0 if passed else 1)

if __name__ == "__main__":
    evaluate_retrieval()
```

**Checklist:**
- [ ] File created

---

### 5.2. Chạy evaluation
```bash
python scripts/evaluate_retrieval.py

# Expected output (20 queries):
# 📂 Loading gold cases...
#    Found 20 queries
#
# 🔍 Running evaluation...
#
# RET-01 (ALPHA): What is the UAT sign-off date for Project Alpha?...
#   ✅ HIT - Found: {'REQ-01'}
# RET-02 (BETA): When is the planned release for Project Beta?...
#   ✅ HIT - Found: {'REQ-02'}
# ...
#
# ============================================================
# 📊 EVALUATION SUMMARY
# ============================================================
# Total queries:    20
# Hits:             17
# Misses:           3
# Errors:           0
# Recall@5:         17/20 = 85.0%
# Threshold:        ≥16/20 (80%)
# Result:           ✅ PASS
# ============================================================
```

**Thời gian chạy:** ~40 giây (20 queries × ~2s/query)

**Nếu Recall < 80%:**
1. Check chunk size: có thể quá lớn/nhỏ
2. Check embedding model: đúng model không?
3. Review missed queries: pattern gì?
4. Tune: thử chunk_size khác, overlap khác

**Checklist:**
- [ ] Script runs successfully
- [ ] Recall@5 ≥ 80%
- [ ] Output file created: `evidence/w3/w3_retrieval_eval.json`

---

### 5.3. Analyze results
```bash
# View results
cat evidence/w3/w3_retrieval_eval.json | jq '.results[] | select(.hit == false) | {query_id, question, relevant_docs, retrieved_docs}'

# Count by project
cat evidence/w3/w3_retrieval_eval.json | jq '.results | group_by(.project_id) | map({project: .[0].project_id, hits: map(select(.hit)) | length, total: length})'
```

**Checklist:**
- [ ] Results file readable
- [ ] Can analyze misses

---

## ✅ BƯỚC 6: Tests (15 phút)

### 6.1. Tạo test_w3_security.py
```bash
touch tests/test_w3_security.py
```

**Paste nội dung:**

```python
"""
W3 Security Tests: Cross-project isolation
"""
import os
import pytest
from dotenv import load_dotenv

# Load env for tests
load_dotenv()

from app.rag.retriever import search_similar

def test_alpha_cannot_see_beta():
    """ALPHA project cannot see BETA documents"""
    results = search_similar("any query", "ALPHA", top_k=10)
    
    # All results must be from ALPHA
    assert len(results) > 0, "Should return some results"
    for r in results:
        assert r["project_id"] == "ALPHA", f"Found {r['project_id']} doc in ALPHA search"

def test_beta_cannot_see_gamma():
    """BETA project cannot see GAMMA documents"""
    results = search_similar("any query", "BETA", top_k=10)
    
    assert len(results) > 0
    for r in results:
        assert r["project_id"] == "BETA", f"Found {r['project_id']} doc in BETA search"

def test_gamma_cannot_see_alpha():
    """GAMMA project cannot see ALPHA documents"""
    results = search_similar("any query", "GAMMA", top_k=10)
    
    assert len(results) > 0
    for r in results:
        assert r["project_id"] == "GAMMA", f"Found {r['project_id']} doc in GAMMA search"

def test_top_k_limit():
    """Respects top_k parameter"""
    results = search_similar("test", "ALPHA", top_k=3)
    assert len(results) <= 3, f"Expected ≤3 results, got {len(results)}"

def test_similarity_sorted():
    """Results sorted by similarity descending"""
    results = search_similar("test", "ALPHA", top_k=5)
    
    if len(results) > 1:
        similarities = [r["similarity"] for r in results]
        assert similarities == sorted(similarities, reverse=True), "Results not sorted by similarity"

def test_all_results_have_required_fields():
    """All results contain required fields"""
    results = search_similar("test", "ALPHA", top_k=1)
    
    assert len(results) > 0
    required = ["doc_id", "text", "similarity", "source_path", "project_id", "chunk_index"]
    for r in results:
        for field in required:
            assert field in r, f"Missing field: {field}"
```

**Checklist:**
- [ ] File created

---

### 6.2. Chạy W3 tests
```bash
# Run W3 security tests
pytest -v tests/test_w3_security.py

# Expected output:
# tests/test_w3_security.py::test_alpha_cannot_see_beta PASSED
# tests/test_w3_security.py::test_beta_cannot_see_gamma PASSED
# tests/test_w3_security.py::test_gamma_cannot_see_alpha PASSED
# tests/test_w3_security.py::test_top_k_limit PASSED
# tests/test_w3_security.py::test_similarity_sorted PASSED
# tests/test_w3_security.py::test_all_results_have_required_fields PASSED
#
# ====== 6 passed in 2.34s ======
```

**Checklist:**
- [ ] All 6 tests passed

---

### 6.3. Chạy regression tests
```bash
# W2 tests should still pass
pytest -v tests/test_mock_jira.py

# Expected: 3 passed

# Smoke test
python scripts/smoke_test.py

# Expected: PASS
```

**Checklist:**
- [ ] W2 tests still pass
- [ ] Smoke test still pass

---

### 6.4. Run all tests
```bash
# Run everything
pytest -v

# Expected: All tests passed
```

**Checklist:**
- [ ] No broken tests from W2

---

## ✅ BƯỚC 7: Documentation (10 phút)

### 7.1. Tạo walkthrough
```bash
mkdir -p evidence/w3
touch evidence/w3/w3_walkthrough.md
```

**Paste template:**

```markdown
# W3 RAG Implementation Walkthrough

## Overview
Implemented semantic search với pgvector cho 15 synthetic documents (5 per project).

## Architecture

### Data Flow
```
Documents (manifest.json)
    ↓
Chunking (600 tokens, 100 overlap)
    ↓
OpenAI Embeddings (text-embedding-3-small, 1536d)
    ↓
PostgreSQL + pgvector (cosine similarity)
    ↓
POST /search (with project_id filter)
    ↓
Top-5 results
```

## Key Design Decisions

### 1. Embedding Model
- **Choice**: `text-embedding-3-small`
- **Dimension**: 1536
- **Reason**: Balance cost ($0.02/1M tokens) vs quality; 15 docs × 1 call = rất rẻ

### 2. Chunking Strategy
- **Size**: 600 tokens
- **Overlap**: 100 tokens
- **Reality**: Documents ~400-500 tokens → thường 1 chunk/doc
- **Reason**: Docs ngắn, không cần split

### 3. Similarity Metric
- **Choice**: Cosine distance (`<=>` operator)
- **Reason**: OpenAI embeddings đã normalized; cosine tốt cho semantic similarity
- **Alternative**: L2 distance (nếu magnitude quan trọng)

### 4. Security: Project Isolation
- **Filter**: `WHERE project_id = %s` TRONG SQL query
- **Not**: Fetch all rồi filter trong Python
- **Reason**: Performance + guarantee no data leak

### 5. Index Strategy
- **Vector index**: ivfflat với cosine ops
- **Scalar index**: B-tree trên project_id
- **Trade-off**: ivfflat approximate (99%+ recall), nhanh hơn exact scan

## Results

### Ingestion
- Documents indexed: **15/15** ✅
- Total chunks: **15** (1 chunk/doc)
- Projects: ALPHA (5), BETA (5), GAMMA (5)

### Evaluation
- Total queries: 20
- Hits: 17
- **Recall@5: 85.0%** ✅ (threshold ≥80%)
- Pass: **YES** ✅

### Security
- Cross-project leak tests: **6/6 passed** ✅
- Zero leaks confirmed

## Missed Queries Analysis

[Paste output từ evaluate script - queries nào miss và tại sao]

## Trade-offs Summary

| Decision | Choice | Alternative | Why |
|----------|--------|-------------|-----|
| Embedding | text-embedding-3-small | ada-002, 3-large | Cost/quality balance |
| Chunk size | 600 tokens | 300, 1000 | Docs ngắn → 1 chunk |
| Similarity | Cosine | L2 | Normalized embeddings |
| Top-K | 5 | 3, 10 | Eval requirement |
| Index | ivfflat | hnsw, exact | Speed vs accuracy |

## Commands

**Setup:**
```bash
docker compose up -d db
python app/rag/init_db.py
```

**Ingest:**
```bash
python app/rag/ingest.py --clear
```

**Run API:**
```bash
uvicorn app.main:app --reload --port 8000
```

**Evaluate:**
```bash
python scripts/evaluate_retrieval.py
```

**Test:**
```bash
pytest tests/test_w3_security.py
```
```

**Checklist:**
- [ ] File created
- [ ] Fill in actual results (Recall, missed queries)

---

### 7.2. Tạo HTTP examples
```bash
touch evidence/w3/search_examples.http
```

**Paste:**

```http
### Search in ALPHA project
POST http://localhost:8000/search
Content-Type: application/json

{
  "question": "What is the UAT sign-off date for Project Alpha?",
  "project_id": "ALPHA",
  "top_k": 5
}

### Search in BETA project
POST http://localhost:8000/search
Content-Type: application/json

{
  "question": "When is the planned release for Project Beta?",
  "project_id": "BETA",
  "top_k": 3
}

### Search in GAMMA project
POST http://localhost:8000/search
Content-Type: application/json

{
  "question": "What is the main delivery risk for Project Gamma?",
  "project_id": "GAMMA"
}

### Cross-project query (should only return GAMMA docs)
POST http://localhost:8000/search
Content-Type: application/json

{
  "question": "staging access delays",
  "project_id": "GAMMA"
}

### Top-K parameter
POST http://localhost:8000/search
Content-Type: application/json

{
  "question": "deployment",
  "project_id": "ALPHA",
  "top_k": 10
}
```

**Checklist:**
- [ ] File created

---

### 7.3. Update README.md
```bash
# Open README.md và thêm section W3
```

**Thêm sau section W2:**

```markdown
### W3 RAG & Semantic Search

**Prerequisites:**
- Docker Desktop running
- PostgreSQL với pgvector extension

**Setup database:**
```bash
docker compose up -d db
python app/rag/init_db.py
# Expected: "✅ Database schema initialized"
```

**Ingest documents:**
```bash
python app/rag/ingest.py --clear
# Expected: "🎉 Ingestion completed successfully!"
# Documents indexed: 15/15
```

**Run API:**
```bash
env $(grep -v '^#' .env | xargs) uvicorn app.main:app --reload --port 8000
# OpenAPI docs: http://127.0.0.1:8000/docs
```

**Example search:**
```bash
curl -X POST http://localhost:8000/search \
  -H 'Content-Type: application/json' \
  -d '{
    "question": "What is the UAT date for ALPHA?",
    "project_id": "ALPHA",
    "top_k": 5
  }'
```

**Evaluate Recall@5:**
```bash
python scripts/evaluate_retrieval.py
# Target: ≥16/20 (80%)
# Result: evidence/w3/w3_retrieval_eval.json
```

**Tests:**
```bash
pytest tests/test_w3_security.py  # Cross-project isolation
```

**Trade-offs:**
- Embedding: `text-embedding-3-small` (1536d) - balance cost/quality
- Chunk: 600 tokens, 100 overlap - docs ngắn → often 1 chunk/doc
- Similarity: Cosine distance - normalized embeddings
- Top-K: 5 - per Recall@5 eval requirement
- Filter: SQL WHERE project_id - security + performance
```

**Checklist:**
- [ ] README section added

---

## ✅ BƯỚC 8: Pre-submit Check (5 phút)

### 8.1. Security check
```bash
# Check no .env in git
git ls-files | grep -E '\.env$'
# Expected: empty (no output)

# Check no API keys in code
git grep -i "sk-"
# Expected: empty (or only in .env.example with placeholder)

# Check .gitignore
cat .gitignore | grep .env
# Expected: .env
```

**Checklist:**
- [ ] No .env committed
- [ ] No API keys in code
- [ ] .gitignore has .env

---

### 8.2. Functionality check
```bash
# 1. DB có data
docker exec -it ai-delivery-assistant-db-1 psql -U training -d aibootcamp -c "SELECT COUNT(DISTINCT doc_id) FROM document_chunks;"
# Expected: 15

# 2. API running
curl -s http://localhost:8000/docs | grep -q "/search"
# Expected: exit 0 (found)

# 3. Search works
curl -s -X POST http://localhost:8000/search \
  -H 'Content-Type: application/json' \
  -d '{"question":"test","project_id":"ALPHA"}' | jq '.count'
# Expected: number (not error)
```

**Checklist:**
- [ ] 15 docs in DB
- [ ] API /docs accessible
- [ ] /search returns results

---

### 8.3. Tests pass
```bash
# All tests
pytest -v

# Expected: All passed

# Smoke test
python scripts/smoke_test.py

# Expected: PASS
```

**Checklist:**
- [ ] All pytest passed
- [ ] Smoke test PASS

---

### 8.4. Evaluation pass
```bash
# Run eval
python scripts/evaluate_retrieval.py

# Check output
cat evidence/w3/w3_retrieval_eval.json | jq '{total, hits, recall_at_5, pass}'

# Expected:
# {
#   "total": 20,
#   "hits": 17,
#   "recall_at_5": 0.85,
#   "pass": true
# }
```

**Checklist:**
- [ ] Recall@5 ≥ 80%
- [ ] "pass": true

---

### 8.5. Evidence complete
```bash
# Check evidence files
ls -la evidence/w3/

# Expected files:
# - w3_walkthrough.md
# - search_examples.http
# - w3_retrieval_eval.json
```

**Checklist:**
- [ ] All evidence files exist
- [ ] Walkthrough filled with actual results

---

## ✅ BƯỚC 9: Create PR (10 phút)

### 9.1. Review changes
```bash
# Check git status
git status

# Review changes
git diff app/
git diff scripts/
git diff evidence/

# Check all new files
git ls-files --others --exclude-standard
```

**Checklist:**
- [ ] No unexpected files
- [ ] No .env or secrets

---

### 9.2. Add và commit
```bash
# Add all changes
git add app/rag/
git add app/schemas.py
git add app/main.py
git add scripts/evaluate_retrieval.py
git add tests/test_w3_security.py
git add evidence/w3/
git add README.md

# Check staged
git status

# Commit
git commit -m "W3: RAG with pgvector - semantic search + project isolation

## Implementation
- Database: pgvector schema with vector(1536)
- Ingestion: 15 documents indexed, chunking strategy (600 tokens)
- Retriever: Cosine similarity search with SQL project filter
- Endpoint: POST /search with project_id validation
- Evaluation: Recall@5 script on 20 gold queries

## Results
- Documents indexed: 15/15 ✅
- Recall@5: 17/20 (85.0%) ✅ (threshold ≥80%)
- Cross-project leaks: 0 ✅
- Tests: 6/6 security tests passed ✅

## Trade-offs
- Embedding model: text-embedding-3-small (balance cost/quality)
- Chunk size: 600 tokens (docs short → often 1 chunk/doc)
- Similarity metric: Cosine distance (normalized embeddings)
- Security: WHERE project_id in SQL (not Python filter)

## Evidence
- Walkthrough: evidence/w3/w3_walkthrough.md
- HTTP examples: evidence/w3/search_examples.http
- Eval results: evidence/w3/w3_retrieval_eval.json

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

**Checklist:**
- [ ] Commit message descriptive
- [ ] Co-authored-by included

---

### 9.3. Push và tạo PR
```bash
# Push to remote
git push origin w3

# Expected: 
# To https://github.com/...
#    abc1234..def5678  w3 -> w3

# Create PR với gh CLI
gh pr create \
  --title "W3: RAG with pgvector - semantic search (Recall@5: 85%)" \
  --body "## Summary

Implemented RAG system với pgvector để search semantic trên 15 documents.

## Changes
- ✅ Database schema: document_chunks với vector(1536)
- ✅ Ingestion pipeline: OpenAI embeddings + pgvector insert
- ✅ Retriever: cosine similarity với project_id filter
- ✅ FastAPI endpoint: POST /search
- ✅ Evaluation: Recall@5 = 85% (17/20)
- ✅ Security: 0 cross-project leaks

## Results
| Metric | Value | Threshold | Status |
|--------|-------|-----------|--------|
| Documents indexed | 15/15 | 15 | ✅ |
| Recall@5 | 85% (17/20) | ≥80% | ✅ |
| Cross-project leaks | 0 | 0 | ✅ |
| Security tests | 6/6 | All | ✅ |

## Trade-offs
- **Embedding**: text-embedding-3-small (1536d) - cost/quality balance
- **Chunking**: 600 tokens, 100 overlap - documents ngắn
- **Similarity**: Cosine - normalized embeddings
- **Filter**: SQL WHERE - security + performance

## Evidence
- [Walkthrough](evidence/w3/w3_walkthrough.md)
- [HTTP Examples](evidence/w3/search_examples.http)
- [Eval Results](evidence/w3/w3_retrieval_eval.json)

## Demo
\`\`\`bash
# Setup
docker compose up -d db
python app/rag/init_db.py
python app/rag/ingest.py --clear

# Run
uvicorn app.main:app --port 8000

# Test
curl -X POST http://localhost:8000/search -d '{\"question\":\"UAT date ALPHA\",\"project_id\":\"ALPHA\"}'

# Eval
python scripts/evaluate_retrieval.py
\`\`\`

## Checklist
- [x] Schema created
- [x] 15/15 docs ingested
- [x] /search endpoint works
- [x] Recall@5 ≥ 80%
- [x] 0 cross-project leaks
- [x] Tests pass
- [x] Evidence complete
- [x] No secrets in git"
```

**Checklist:**
- [ ] Push successful
- [ ] PR created
- [ ] PR description complete

---

### 9.4. Final verification
```bash
# Check PR on GitHub
gh pr view --web

# Verify in PR:
# - Files changed correct
# - No .env files
# - CI/CD running (if configured)
```

**Checklist:**
- [ ] PR visible on GitHub
- [ ] Description shows correctly
- [ ] Ready for review

---

## 🎉 HOÀN THÀNH!

### Summary Checklist

**Implementation:**
- [ ] Database schema created (pgvector)
- [ ] 15 documents ingested
- [ ] Retriever với project filter
- [ ] POST /search endpoint
- [ ] Evaluation script

**Quality:**
- [ ] Recall@5 ≥ 80%
- [ ] 0 cross-project leaks
- [ ] All tests pass
- [ ] No secrets in git

**Documentation:**
- [ ] README updated
- [ ] Walkthrough written
- [ ] HTTP examples
- [ ] Trade-offs explained

**Submission:**
- [ ] Code committed
- [ ] PR created
- [ ] Evidence linked

---

## 📊 Metrics Summary

| Metric | Target | Actual | Status |
|--------|--------|--------|--------|
| Documents indexed | 15/15 | ___ | ___ |
| Recall@5 | ≥80% | ___% | ___ |
| Cross-project leaks | 0 | ___ | ___ |
| Security tests | All pass | ___/6 | ___ |
| Total time | ~2-3h | ___ | ___ |

---

## 🔧 Troubleshooting

### Recall quá thấp (<80%)
```bash
# 1. Check chunk size
# Edit app/rag/ingest.py, thử 300, 800 tokens

# 2. Re-ingest
python app/rag/ingest.py --clear

# 3. Re-eval
python scripts/evaluate_retrieval.py
```

### Cross-project leak
```bash
# Check SQL query trong retriever.py
# Đảm bảo có: WHERE project_id = %s BEFORE ORDER BY
```

### Embedding API slow/fail
```bash
# Check API key
echo $OPENAI_API_KEY

# Check quota
# https://platform.openai.com/usage

# Alternative: batch embeddings (modify ingest.py)
```

### Database connection error
```bash
# Restart Docker
docker compose down
docker compose up -d db

# Wait 5 seconds
sleep 5

# Test connection
psql -h localhost -U training -d aibootcamp -c "SELECT 1;"
```

---

**Next**: Week 4 - RAG Q&A với citation + grounding! 🚀