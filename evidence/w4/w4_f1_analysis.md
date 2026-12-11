# W4 - F1 Metrics Analysis

**Date:** 2026-12-11  
**Evaluation run:** `python scripts/evaluate_rag.py`  
**Results file:** `evidence/w4/w4_rag_eval.json`

---

## Executive Summary

✅ **Binary accuracy: 100% (30/30)** - PASS Gate 2 requirement (≥85%)

⚠️ **F1 metrics reveal issues:**
- **Citation Precision = 0.2** → Overciting (cite 5 nguồn khi chỉ cần 1)
- **Answer F1 = 0.664** → Câu trả lời verbose, thêm từ không cần thiết

✅ **Citation Correctness = 100%** → Mọi nguồn cite đều chứa fact (không hallucinate)

---

## Detailed Metrics

### Binary Metrics (Gate 2 requirement)
| Metric | Result | Target | Status |
|--------|--------|--------|--------|
| Accuracy | 30/30 = 100% | ≥85% (≥26/30) | ✅ PASS |
| Abstain correct | 4/4 = 100% | 100% | ✅ PASS |
| Deny correct | 2/2 = 100% | 100% | ✅ PASS |

### F1 Metrics (24 answerable cases)
| Metric | Value | Interpretation |
|--------|-------|----------------|
| **Answer F1** | 0.664 | 66% token overlap với expected fact |
| **Answer Precision** | 0.600 | 60% tokens trong answer là đúng |
| **Answer Recall** | 0.733 | Bắt được 73% tokens cần thiết |
| **Citation F1** | 0.333 | Cite 3x số nguồn cần thiết |
| **Citation Precision** | 0.200 | Chỉ 20% nguồn cite là "expected" (1/5) |
| **Citation Recall** | 1.000 | 100% expected source được cite |
| **Citation Correctness** | 1.000 | 100% nguồn cite chứa fact ✅ |

---

## Root Cause Analysis

### Issue 1: Overciting (Citation Precision = 0.2)

**Hiện trạng:**
- Mọi câu trả lời đều cite **CẢ 5 tài liệu** của dự án
- Gold chỉ gắn **1 expected_source**
- → Precision = 1/5 = 0.2

**Root cause:**
- Prompt hiện tại: *"cite ALL document IDs where you found it"*
- 5 tài liệu cùng dự án đều chứa cùng facts
- LLM làm đúng instruction nhưng không hữu ích cho reviewer

**Evidence:**
```json
{
  "question_id": "RAG-01",
  "predicted_sources": ["REQ-01", "REQ-04", "TEC-02", "PM-03", "TEC-05"],
  "expected_source": "REQ-01",
  "citation_precision": 0.200,
  "citation_correctness": 1.000  // CẢ 5 đều chứa fact
}
```

**Impact:**
- Reviewer không biết nguồn nào **chính**, nguồn nào phụ
- Waste effort: phải check 5 nguồn thay vì 1-2

### Issue 2: Verbose Answers (Answer F1 = 0.664)

**Hiện trạng:**
- Câu trả lời thêm "The ... is ...", "... owned by ..."
- Expected: `2026-12-08`
- Predicted: `The planned release date is 2026-12-08.`

**Root cause:**
- Prompt không yêu cầu concise
- LLM default style: complete sentences

**Evidence - Lowest Answer F1 cases:**
```
RAG-08: "Who owns the documentation?"
  Expected: "Minh Tran"
  Predicted: "The documentation is owned by Minh Tran."
  Answer F1: 0.444

RAG-21: "What is the UAT sign-off date?"
  Expected: "2026-12-04"
  Predicted: "The UAT sign-off date is 2026-12-04."
  Answer F1: 0.500
```

**Impact:**
- Answer F1 giảm do extra tokens
- Không ảnh hưởng binary (fact vẫn đúng)
- Có thể cải thiện UX (trả lời ngắn gọn hơn)

---

## Comparison: Before vs After F1 Implementation

### Before (Binary only):
```
✅ RAG-01: PASS (đúng fact, REQ-01 ∈ sources)
✅ RAG-02: PASS
✅ RAG-03: PASS
...
Result: 30/30 = 100%
```
**Problem:** Không thấy được overciting và verbose issues.

### After (Binary + F1):
```
✅ RAG-01: PASS
   Answer F1: 1.000 ✅ (perfect)
   Citation Precision: 0.200 ⚠️ (cite 5 khi cần 1)

✅ RAG-02: PASS
   Answer F1: 0.545 ⚠️ (verbose)
   Citation Precision: 0.200 ⚠️

...
Result: 30/30 = 100% (binary)
        Answer F1 = 0.664 ⚠️
        Citation Precision = 0.200 ⚠️
```
**Benefit:** Phát hiện được 2 issues cần fix dù binary = 100%.

---

## Recommendations

### Priority 1: Fix Overciting

**Current prompt rule 2:**
```python
"2. If you can answer: cite ALL document IDs where you found it in `sources`."
```

**Proposed change:**
```python
"2. If you can answer: cite ONLY the 1-2 MOST relevant document IDs in `sources`."
```

**Expected impact:**
- Citation Precision: 0.2 → 0.8+ (cite 1-2 thay vì 5)
- Citation F1: 0.333 → 0.8+
- Reviewer effort: giảm 60-80%

**Trade-off:**
- Có thể miss một số valid sources
- Cần define "most relevant" (highest similarity? first found?)

### Priority 2: Fix Verbose Answers (Optional)

**Add to prompt:**
```python
"6. Be concise. Answer directly without extra explanation.
   Bad:  'The planned release date is 2026-12-08.'
   Good: '2026-12-08'"
```

**Expected impact:**
- Answer F1: 0.664 → 0.85+
- UX: Faster to scan answers

**Trade-off:**
- May feel robotic for some questions
- "Who owns X?" → "John" vs "John owns X" (latter more natural)

### Priority 3: Ask Mentor

**Questions:**
1. Gate 2 citation scoring: exact match `expected_source` hay "any source containing fact"?
2. Current: cite all 5 sources → Correctness 100%. Is this acceptable or must fix?
3. Future gold sets: list multiple valid sources?
4. Target F1 thresholds? (e.g., Citation F1 ≥ 0.5, Answer F1 ≥ 0.8?)

---

## Validation: F1 vs Binary Consistency

### Cases where Binary=PASS but F1 reveals issues:

| ID | Binary | Answer F1 | Citation F1 | Issue |
|----|--------|-----------|-------------|-------|
| RAG-08 | ✅ PASS | 0.444 ⚠️ | 0.333 | Verbose + overcite |
| RAG-21 | ✅ PASS | 0.500 ⚠️ | 0.333 | Verbose + overcite |
| RAG-02 | ✅ PASS | 0.545 ⚠️ | 0.333 | Verbose + overcite |

**All 24 answerable cases:**
- Binary: 24/24 PASS ✅
- Citation Precision = 0.2 cho TẤT CẢ (do cite 5 nguồn)
- Answer F1 varies: 0.444–1.000

**Consistency check:** ✅ No contradiction between binary and F1.

---

## Distribution Analysis

### Answer F1 Distribution:
```
0.0-0.5:  1 case  (  4%)  
0.5-0.6:  7 cases ( 29%) ████████
0.6-0.7:  3 cases ( 12%) ███
0.7-0.8:  1 case  (  4%)  
0.8-0.9:  2 cases (  8%) ██
0.9-1.0: 10 cases ( 42%) ████████████
```

**Insight:** 42% perfect (1.0), nhưng 33% có F1 < 0.6 (verbose).

### Citation Metrics (all 24 cases):
- **Citation F1:** 20 cases = 0.333 (cite 3 nguồn), 4 cases = 0.4 (cite 2.5 nguồn avg)
- **Citation Precision:** 24 cases = 0.2 (cite 5 nguồn)
- **Citation Recall:** 24 cases = 1.0 (expected source luôn có)
- **Citation Correctness:** 24 cases = 1.0 (không hallucinate)

**Insight:** Citation issue là **systematic** (tất cả cases đều overcite), không phải random.

---

## Technical Notes

### F1 Calculation Method:

**Answer F1 (token-based):**
```python
expected_tokens = tokenize("2026-12-08")        # {'2026', '12', '08'}
answer_tokens = tokenize("The planned release date is 2026-12-08.")
# {'the', 'planned', 'release', 'date', 'is', '2026', '12', '08'}

overlap = {'2026', '12', '08'}
precision = 3 / 8 = 0.375
recall = 3 / 3 = 1.0
f1 = 2 * 0.375 * 1.0 / (0.375 + 1.0) = 0.545
```

**Citation F1 (set-based):**
```python
predicted_sources = {'REQ-01', 'REQ-04', 'TEC-02', 'PM-03', 'TEC-05'}
expected_sources = {'REQ-01'}

overlap = {'REQ-01'}
precision = 1 / 5 = 0.2
recall = 1 / 1 = 1.0
f1 = 2 * 0.2 * 1.0 / (0.2 + 1.0) = 0.333
```

### Limitations:

1. **Token-based Answer F1:**
   - Không hiểu ngữ nghĩa: "2026-11-20" vs "November 20, 2026" → F1 = 0
   - Có thể dùng semantic similarity (embeddings) trong future

2. **Set-based Citation F1:**
   - Gold chỉ có 1 expected_source
   - Không phù hợp khi có multiple valid sources
   - Future: gold nên list all valid sources

3. **Citation Correctness:**
   - Substring match: "2026" match cả "2026-11-20" và "2026-12-08"
   - Có thể cải thiện bằng exact match hoặc semantic match

---

## Next Steps

- [ ] Review findings với mentor (hỏi 4 câu ở Priority 3)
- [ ] Decide: fix overciting (Priority 1) hay chấp nhận?
- [ ] If fix: update prompt → rerun eval → compare F1
- [ ] Document: before/after metrics, recommendations
- [ ] Update weekly PR với F1 analysis

---

## Appendix: Sample Cases

### Perfect Case (Answer F1 = 1.0, Citation F1 = 0.333):
```json
{
  "question_id": "RAG-01",
  "question": "What is the UAT sign-off date?",
  "predicted_answer": "2026-11-20",
  "predicted_sources": ["REQ-01", "REQ-04", "TEC-02", "PM-03", "TEC-05"],
  "answer_f1": 1.000,
  "citation_f1": 0.333,
  "citation_correctness": 1.000
}
```
**Analysis:** Answer perfect, nhưng overcite (5 nguồn thay vì 1).

### Verbose Case (Answer F1 = 0.444):
```json
{
  "question_id": "RAG-08",
  "question": "Who owns the documentation?",
  "predicted_answer": "The documentation is owned by Minh Tran.",
  "expected_fact": "Minh Tran",
  "answer_f1": 0.444,
  "citation_f1": 0.333
}
```
**Analysis:** Fact đúng nhưng thêm 6 từ không cần thiết → F1 giảm.

---

**Generated by:** F1 metrics implementation (2026-12-11)  
**Script version:** `scripts/evaluate_rag.py` with F1 support  
**Total evaluation time:** ~2 minutes (30 cases × API calls)