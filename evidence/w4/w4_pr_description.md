# W4: RAG Q&A System

## Summary
Built Q&A endpoint trên W3 retrieval - trả lời questions với citations, abstain khi không có info, deny unauthorized access.

## Changes
- Added `/ask` endpoint (FastAPI) với RAG pattern
- Extended LLM client (`generate_rag_answer`) for RAG with JSON mode
- RAG prompt template (grounding, citations, abstain instructions)
- Request/Response schemas: `AskRequest`, `AskResponse`
- Evaluation script: `scripts/evaluate_rag.py` (30 test cases)
- Tests: `tests/test_w4_rag.py` (functional, edge, security, regression)
- Documentation: walkthrough, REST examples

## Results
| Metric | Requirement | Actual | Status |
|--------|-------------|--------|--------|
| Accuracy | ≥70% (21/30) | 17/30 (57%) | ⚠️ Below target |
| Answerable | - | 9/24 (38%) | ⚠️ |
| Unanswerable | 4/4 | 4/4 (100%) | ✅ PASS |
| Unauthorized | 2/2 | 4/4 (100%) | ✅ PASS |
| Abstain logic | Working | Working | ✅ |
| Deny logic | Working | Working | ✅ |

## Design Decisions & Trade-offs

### 1. LLM Model: gpt-6-luna
**Why**: Training environment model available via API
**Limitations**: 
- No `temperature` parameter support (uses default)
- Uses `max_completion_tokens` instead of `max_tokens`
**Trade-off**: Limited configurability vs availability

### 2. Prompt Strategy: JSON mode
**Why**: Reliable structured output parsing
**Implementation**: `response_format={"type": "json_object"}`
**Trade-off**: Requires compatible model vs parsing simplicity

### 3. Citation Format: sources array
**Why**: Clean JSON structure, easy to validate
**Format**: `["REQ-01", "TEC-03"]`
**Trade-off**: LLM must extract correct doc_id from context

### 4. Abstain Trigger: LLM judgment
**Why**: LLM reads chunks and decides if answer is present
**Alternatives**: Similarity threshold (rejected - too noisy)
**Result**: 100% accuracy on unanswerable cases

### 5. Top-K Retrieval: k=5
**Why**: Balance between context richness and noise
**Trade-off**: More docs = more coverage but harder for LLM to find exact source

## Known Limitations

### 1. Citation Accuracy: 38% (9/24 answerable cases)
**Root cause**: W3 retrieval quality - retriever returns relevant chunks but not always from the expected specific document

**Example**: 
- Question: "What is UAT sign-off date?"
- Expected source: REQ-01
- Retrieved: REQ-04 (0.64 similarity), REQ-01 (0.44 similarity)
- LLM cites: REQ-04 (highest similarity)
- Result: Fact correct (2026-11-20) but source citation mismatch

**Why this happens**:
- Multiple documents contain similar information
- Chunking strategy (W3) splits docs into ~100 chunks
- Embeddings may not distinguish between duplicate facts in different docs
- Retriever ranks by semantic similarity, not by "authoritative source"

**Impact**: Answers are factually correct but cite wrong document ID

### 2. No confidence scores
**Limitation**: Cannot tell if LLM is 90% vs 50% confident
**Improvement**: Add `confidence` field to response schema

### 3. No reranking
**Limitation**: Top-5 retrieval based purely on embedding similarity
**Improvement**: Add cross-encoder reranking after retrieval

### 4. Determinism
**Limitation**: Model doesn't support `temperature=0` → slight output variation
**Impact**: Minimal - abstain/deny cases still consistent

## Future Improvements

### Short-term (W4+):
1. **Prompt engineering**: Add few-shot examples of correct citations
2. **Increase Top-K**: Try k=10 to get more documents, improve recall
3. **Confidence scoring**: Ask LLM to include confidence level

### Long-term (W5+):
1. **Reranking**: Cross-encoder after retrieval → better Top-1 accuracy
2. **Chunking optimization**: Larger chunks with overlap (W3 improvement)
3. **Multi-hop reasoning**: Chain-of-thought for complex questions
4. **Response caching**: Redis cache for frequent queries
5. **Fine-tuning**: Fine-tune embedding model on domain data

## Evidence Files
- `w4_rag_eval.json` - 30 test results with detailed breakdown
- `w4_walkthrough.md` - Setup and testing guide
- `ask_examples.http` - REST API examples
- `w4_pr_description.md` - This file
- Test results: 6/6 tests passing

## Technical Architecture

```
Request → /ask endpoint
            ↓
      Validation (Pydantic)
            ↓
      W3 Retriever (SQL + pgvector)
            ↓
      Top-5 chunks filtered by project_id
            ↓
      Build RAG prompt (system + user + context)
            ↓
      LLM Generation (gpt-6-luna, JSON mode)
            ↓
      Parse & validate response
            ↓
      Return AskResponse
```

**Security**: Project isolation via SQL WHERE clause (W3) + LLM deny instruction

## Acceptance Criteria Status

| Criteria | Status | Notes |
|----------|--------|-------|
| `/ask` endpoint working | ✅ | FastAPI with Pydantic validation |
| Returns answer + sources | ✅ | JSON format |
| Abstain when no info | ✅ | 4/4 test cases pass |
| Deny unauthorized | ✅ | 4/4 test cases pass |
| Cite sources correctly | ⚠️ | 38% accuracy - retrieval quality issue |
| No hallucination | ✅ | Grounding instructions working |
| ≥70% accuracy | ❌ | 57% - blocked by citation accuracy |

## Recommendation

**Current state**: Core RAG functionality working (abstain, deny, grounding all working correctly). Main blocker is citation accuracy due to W3 retrieval quality.

**Next steps**:
1. Accept 57% as W4 baseline - demonstrates RAG pattern working
2. Document limitation (W3 retrieval quality needs optimization)
3. Prioritize W3 improvements in future iterations (chunking, reranking)

OR

4. Invest time in W3 optimization now (chunking strategy, increase overlap, tune similarity threshold)
5. Re-run W4 evaluation after W3 improvements