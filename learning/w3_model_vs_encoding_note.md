# W3 Note: Model vs Encoding trong Chunking

## 🤔 Câu Hỏi Thường Gặp

**"Tại sao dùng `encoding_name="cl100k_base"` thay vì `model="gpt-4"`?"**

---

## 📊 Phân Biệt 2 Khái Niệm

### 1. EMBEDDING_MODEL trong .env (OpenAI API)

```bash
EMBEDDING_MODEL=text-embedding-3-small  # ✅ Model thật để gọi API
```

**Dùng để:**
- Gọi OpenAI API: `client.embeddings.create(model=...)`
- Tạo vector embeddings (1536 chiều)
- **Có cost**: mỗi call tốn tiền

**Ví dụ trong code:**
```python
# app/rag/ingest.py
response = client.embeddings.create(
    model=os.environ["EMBEDDING_MODEL"],  # text-embedding-3-small
    input=text
)
embedding = response.data[0].embedding  # [0.123, -0.456, ...]
```

---

### 2. encoding_name trong chunker.py (Local tokenization)

```python
encoding = tiktoken.get_encoding("cl100k_base")  # ✅ Encoding để đếm tokens
```

**Dùng để:**
- **Đếm tokens** trước khi chunk
- **Chia chunks** theo số tokens
- **KHÔNG** gọi API
- **FREE**: chạy local, không tốn tiền

**Ví dụ trong code:**
```python
# app/rag/chunker.py
def count_tokens(text: str, encoding_name: str = "cl100k_base") -> int:
    encoding = tiktoken.get_encoding(encoding_name)
    return len(encoding.encode(text))  # Chỉ đếm, không gọi API
```

---

## 🔍 Tại Sao Không Dùng `model="text-embedding-3-small"`?

### Option A: Dùng model name (CŨ)
```python
def count_tokens(text: str, model: str = "text-embedding-3-small"):
    encoding = tiktoken.encoding_for_model(model)  # Lookup: model → encoding
    return len(encoding.encode(text))
```

**Vấn đề:**
1. ❌ Phải lookup từ model → encoding (slower)
2. ❌ Nếu model không tồn tại trong tiktoken → crash
3. ❌ Không rõ ràng: đang count tokens, không phải dùng model

### Option B: Dùng encoding name (MỚI) ✅
```python
def count_tokens(text: str, encoding_name: str = "cl100k_base"):
    encoding = tiktoken.get_encoding(encoding_name)  # Direct
    return len(encoding.encode(text))
```

**Ưu điểm:**
1. ✅ Direct access (faster)
2. ✅ Rõ ràng: dùng encoding, không phải model
3. ✅ Stable: encoding name ít thay đổi hơn model name

---

## 📋 Mapping: Model → Encoding

| Model | Encoding | Note |
|-------|----------|------|
| gpt-4 | cl100k_base | Chat model |
| gpt-3.5-turbo | cl100k_base | Chat model |
| text-embedding-3-small | cl100k_base | ✅ Embedding (W3) |
| text-embedding-3-large | cl100k_base | Embedding |
| text-embedding-ada-002 | cl100k_base | Embedding (old) |
| gpt-3 | p50k_base | Old model |

**Kết luận:** Hầu hết models hiện đại đều dùng `cl100k_base`.

---

## 🎯 Best Practice

### ❌ KHÔNG NÊN:
```python
# Nhầm lẫn giữa API model và tokenizer
def chunk_text(model: str = "gpt-4"):  # ← Confusing
    encoding = tiktoken.encoding_for_model(model)
```

### ✅ NÊN:
```python
# Rõ ràng: dùng encoding để tokenize
def chunk_text(encoding_name: str = "cl100k_base"):
    encoding = tiktoken.get_encoding(encoding_name)
```

---

## 🔄 Flow Hoàn Chỉnh W3

```
Document Text
    ↓
[1] Chunking (LOCAL - FREE)
    ├─ tiktoken.get_encoding("cl100k_base")
    ├─ count_tokens() → 450 tokens
    └─ chunk_text() → 1 chunk
    ↓
[2] Embedding (API - COST)
    ├─ OpenAI API
    ├─ model="text-embedding-3-small"
    └─ → vector(1536)
    ↓
[3] Storage
    └─ PostgreSQL pgvector
```

**Key point:**
- **Bước 1**: Dùng encoding để chunk (local)
- **Bước 2**: Dùng model để embedding (API)

---

## 💡 Tóm Tắt

| Khái niệm | Dùng ở đâu | Mục đích | Cost |
|-----------|-----------|----------|------|
| EMBEDDING_MODEL | .env, ingest.py, retriever.py | API call tạo vectors | $$$ |
| encoding_name | chunker.py | Đếm tokens local | FREE |

**Rule:**
> Khi **đếm/chia tokens** → dùng **encoding_name**  
> Khi **gọi API tạo embeddings** → dùng **model name**

---

## ✅ Code Đúng (W3)

### .env
```bash
EMBEDDING_MODEL=text-embedding-3-small  # ← Cho API
```

### chunker.py
```python
def count_tokens(text: str, encoding_name: str = "cl100k_base"):  # ← Cho tokenize
    encoding = tiktoken.get_encoding(encoding_name)
    return len(encoding.encode(text))
```

### ingest.py
```python
model = os.environ["EMBEDDING_MODEL"]  # text-embedding-3-small
response = client.embeddings.create(model=model, input=text)  # ← API call
```

---

## 🔧 Nếu Muốn Sync Model & Encoding

Nếu lo lắng model và encoding không khớp, có thể thêm validation:

```python
# chunker.py
import os

EMBEDDING_MODEL = os.environ.get("EMBEDDING_MODEL", "text-embedding-3-small")

# Map model → encoding
MODEL_TO_ENCODING = {
    "text-embedding-3-small": "cl100k_base",
    "text-embedding-3-large": "cl100k_base",
    "text-embedding-ada-002": "cl100k_base",
}

DEFAULT_ENCODING = MODEL_TO_ENCODING.get(EMBEDDING_MODEL, "cl100k_base")

def count_tokens(text: str, encoding_name: str = DEFAULT_ENCODING):
    encoding = tiktoken.get_encoding(encoding_name)
    return len(encoding.encode(text))
```

**Nhưng thực tế:** Không cần thiết vì tất cả OpenAI embeddings đều dùng `cl100k_base`.

---

**File này giải thích:** Sự khác biệt giữa model (API) và encoding (tokenize)  
**Related files:** 
- `app/rag/chunker.py` - Implementation
- `w3_step_by_step_guide.md` - Hướng dẫn thực hành