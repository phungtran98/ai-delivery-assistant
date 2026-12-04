# W3 Changes Summary - Chunker Review & Fix

**Date**: 2026-12-02  
**Branch**: w3  
**Status**: ✅ Completed

---

## 📝 Changes Made

### 1. app/rag/chunker.py ✅

**Changed:**
- `model: str = "gpt-4"` → `encoding_name: str = "cl100k_base"`
- `tiktoken.encoding_for_model(model)` → `tiktoken.get_encoding(encoding_name)`
- Variable name: `chunk_text` → `chunk_str` (avoid shadowing)
- Added proper docstrings with Args section

**Reason:**
- Clarity: Đang dùng encoding để tokenize, không phải model để API call
- Correctness: `cl100k_base` là encoding cho text-embedding-3-*
- Performance: Direct encoding access faster than model lookup
- Semantics: "count tokens" ≠ "use model"

**Before:**
```python
def count_tokens(text: str, model: str = "gpt-4") -> int:
    encoding = tiktoken.encoding_for_model(model)
    return len(encoding.encode(text))
```

**After:**
```python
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
```

---

### 2. learning/w3_step_by_step_guide.md ✅

**Updated:**
- Section 2.1 Chunker code example
- Changed all `model="gpt-4"` → `encoding_name="cl100k_base"`
- Updated docstrings to match actual implementation

**Location:** Lines 379-464

---

### 3. learning/w3_implementation_steps.md ✅

**Updated:**
- Section 2.1 Chunker skeleton code
- Added note about `cl100k_base` encoding
- Updated trade-offs explanation

**Location:** Lines 139-156

---

### 4. learning/w3_model_vs_encoding_note.md ✅ NEW

**Created:** New documentation file explaining:
- Difference between EMBEDDING_MODEL (.env) vs encoding_name (chunker)
- When to use model name (API calls) vs encoding name (tokenization)
- Mapping table: model → encoding
- Flow diagram: document → chunking → embedding → storage
- Best practices and common mistakes

**Purpose:** Clear up confusion about "why not use embedding model in chunker?"

---

### 5. learning/w3_changes_summary.md ✅ NEW

**Created:** This file - summary of all changes made

---

## 🎯 Impact Analysis

### ✅ No Breaking Changes
- Function signatures compatible (default parameter)
- Existing calls without parameters still work
- Behavior identical (same encoding `cl100k_base`)

### ✅ Improved Code Quality
- More explicit about what's happening (encoding, not model)
- Better performance (direct encoding access)
- Clearer semantics (tokenize ≠ API call)

### ✅ Better Documentation
- 3 docs updated with correct examples
- 1 new doc explaining the concept
- Comments/docstrings improved

---

## 🔍 Technical Details

### Encoding Comparison

| Model | Encoding | In tiktoken? |
|-------|----------|--------------|
| gpt-4 | cl100k_base | ✅ Yes |
| text-embedding-3-small | cl100k_base | ✅ Yes |
| text-embedding-3-large | cl100k_base | ✅ Yes |
| text-embedding-ada-002 | cl100k_base | ✅ Yes |

**Result:** All use same encoding → behavior unchanged

### Token Count Test

```python
# Before (model="gpt-4")
count_tokens("Hello world", model="gpt-4")  # → 2

# After (encoding_name="cl100k_base")
count_tokens("Hello world", encoding_name="cl100k_base")  # → 2

# SAME RESULT ✅
```

---

## 📋 Verification Checklist

- [x] Code changes in `app/rag/chunker.py`
- [x] Documentation updated in `w3_step_by_step_guide.md`
- [x] Documentation updated in `w3_implementation_steps.md`
- [x] New explanation doc created: `w3_model_vs_encoding_note.md`
- [x] No linter warnings (fixed shadowing, unused param)
- [x] Semantics correct (encoding vs model)
- [x] Backward compatible (default params)

---

## 🚀 Next Steps

**Ready to continue W3 implementation:**

1. ✅ Chunker reviewed and fixed
2. ⏭️ Next: Continue Bước 0 - Start Docker PostgreSQL
3. ⏭️ Then: Bước 1 - Database Schema

**No further action needed on chunker.**

---

## 📚 Reference

**Files modified:**
- `app/rag/chunker.py`
- `learning/w3_step_by_step_guide.md`
- `learning/w3_implementation_steps.md`

**Files created:**
- `learning/w3_model_vs_encoding_note.md`
- `learning/w3_changes_summary.md`

**Key learning:**
> **API model** (EMBEDDING_MODEL) ≠ **Tokenizer encoding** (cl100k_base)  
> Use model name for API calls, encoding name for tokenization.

---

**Status**: All changes reviewed and applied ✅  
**Branch**: w3  
**Ready for**: Continue implementation from Bước 0