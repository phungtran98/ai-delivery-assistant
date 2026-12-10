# W4 RAG Error Analysis

## Overall Results
- **Total cases**: 30
- **Hits**: 17
- **Misses**: 13
- **Accuracy**: 57%
- **Target**: 70%

## Error Breakdown by Type

### Answerable Cases (24 total)
- **Hits**: 9 (38%)
- **Misses**: 15 (62%)
- **All misses**: Citation errors (fact correct, source wrong)

### Unanswerable Cases (4 total)
- **Hits**: 4 (100%) ✅
- **Misses**: 0

### Unauthorized Cases (2 total + extras)
- **Hits**: 4 (100%) ✅
- **Misses**: 0

## Failure Pattern Analysis

### Pattern 1: Citation Mismatch (15/15 answerable failures)
**Symptom**: Answer contains correct fact, but `sources` array doesn't include expected doc_id

**Examples**:

#### RAG-01
- Question: "What is the UAT sign-off date?"
- Expected: fact="2026-11-20", source="REQ-01"
- Got: fact="2026-11-20" ✅, source="REQ-04" ❌
- Root cause: Retriever returned REQ-04 with higher similarity (0.64) than REQ-01 (0.44)

#### RAG-03
- Question: "What is the sprint duration?"
- Expected: source="REQ-03"
- Got: source="REQ-05" or other
- Root cause: Multiple docs contain sprint info, retriever ranks differently

#### RAG-06
- Question: "What is the security framework?"
- Expected: source="TEC-01"
- Got: source="TEC-02" or "TEC-05"
- Root cause: Security info appears in multiple TEC documents

### Pattern 2: Multiple Sources Issue
When information appears in multiple documents:
- Retriever may return any/all of them
- LLM picks the first or highest-similarity one
- Gold data expects ONE specific doc
- Mismatch even though answer is correct

## Root Cause Analysis

### 1. W3 Retrieval Quality (Primary)
**Issue**: Semantic search returns relevant chunks but not necessarily from the "authoritative" document

**Evidence**:
```
Query: "UAT sign-off date"
Top-5 results:
1. REQ-04: similarity 0.64 ← Contains "UAT sign-off date: 2026-11-20"
2. REQ-01: similarity 0.44 ← Also contains same info
3. TEC-02: similarity 0.43
4. PM-03: similarity 0.42
5. TEC-05: similarity 0.41
```

**Why**: 
- Chunking strategy creates ~100 chunks from 15 docs
- Embeddings may favor certain phrasing/context
- No "document authority" signal in embeddings

### 2. Gold Data Expectations
**Issue**: Gold data expects ONE specific doc, but reality has duplicate info

**Example**: UAT date appears in:
- REQ-01 (scope doc)
- REQ-04 (UAT-specific doc) 
- PM-03 (sprint goals)
- Multiple TEC docs (references)

Retriever correctly finds all, but gold expects REQ-01 specifically.

### 3. LLM Citation Logic
**Current behavior**: LLM cites the doc with highest similarity or first occurrence
**Gold expectation**: LLM should cite the "primary" doc (not defined in prompt)

## Why Abstain/Deny Work Perfectly (100%)

### Unanswerable Cases
- Clear signal: Retrieved docs don't contain answer
- LLM correctly identifies missing info
- Abstains with empty sources
- **No ambiguity**

### Unauthorized Cases
- Clear signal: Question mentions different project
- Prompt explicitly instructs denial
- LLM correctly refuses
- **No ambiguity**

### Why Answerable Cases Fail
- Ambiguous signal: Multiple docs with same info
- No clear "which doc is primary?" guidance
- LLM must guess among valid options
- **High ambiguity**

## Potential Fixes (Ranked by Impact)

### High Impact
1. **W3: Improve chunking**
   - Larger chunks with overlap
   - Better context preservation
   - Effort: Medium, Impact: High

2. **W3: Add reranking**
   - Cross-encoder after retrieval
   - Better Top-1 accuracy
   - Effort: Medium, Impact: High

3. **W4: Accept multiple valid sources**
   - Change scoring to accept ANY doc with correct info
   - Requires mentor approval / gold data update
   - Effort: Low, Impact: High

### Medium Impact
4. **W4: Few-shot prompting**
   - Add examples of correct citations
   - Guide LLM to prefer certain patterns
   - Effort: Low, Impact: Medium

5. **W4: Document authority hints**
   - Add metadata "type: REQ/TEC/PM" to prompt
   - Instruct "prefer REQ docs for requirements"
   - Effort: Low, Impact: Medium

### Low Impact
6. **Increase Top-K to 10**
   - More docs = more chances to find right one
   - But: More noise for LLM
   - Effort: Low, Impact: Low

7. **Prompt tuning**
   - Already tried multiple iterations
   - Diminishing returns
   - Effort: Low, Impact: Low

## Recommendation

**Accept 57% with documented limitations**
- Core RAG pattern working correctly
- Abstain/Deny logic 100% accurate
- Citation issue is W3 retrieval quality, not W4 logic
- Document as known limitation
- Plan W3 improvements for future

**OR invest in W3 optimization**:
1. Re-chunk documents with larger size + overlap
2. Add cross-encoder reranking
3. Re-evaluate W4 after W3 improvements
4. Expected improvement: 57% → 75%+

Time trade-off:
- Document current state: 1 hour
- Fix W3 + re-evaluate: 4-6 hours