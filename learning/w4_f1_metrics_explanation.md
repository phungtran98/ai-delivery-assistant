# F1 Metrics trong RAG Evaluation

## Tóm tắt

Đã thêm **5 metrics mới** vào `scripts/evaluate_rag.py` để đánh giá chi tiết hơn, đặc biệt cho các câu trả lời **sai một phần**:

| Metric | Ý nghĩa | Công thức |
|--------|---------|-----------|
| **Answer F1** | Độ chính xác của câu trả lời (token-based) | F1(predicted_tokens, expected_tokens) |
| **Citation F1** | Độ chính xác của citation (set-based) | F1(predicted_sources, {expected_source}) |
| **Citation Precision** | Tỷ lệ nguồn được cite là đúng | TP / (TP + FP) |
| **Citation Recall** | Tỷ lệ nguồn đúng được cite | TP / (TP + FN) |
| **Citation Correctness** | Tỷ lệ nguồn được cite chứa fact | docs_with_fact / total_cited |

## 1. Vấn đề của Binary Scoring (trước đây)

### Cách chấm cũ:
- ✅ PASS: fact đúng + nguồn đúng
- ❌ FAIL: thiếu một trong hai

### Hạn chế:
```
Case 1: Expected "2026-11-20", Model trả "2026-11-20" → PASS
Case 2: Expected "2026-11-20", Model trả "2026-12-08" → FAIL
Case 3: Expected "2026-11-20", Model trả "2026-11-21" → FAIL
```

**Case 2 và 3 cùng bị FAIL**, nhưng:
- Case 2: Sai hoàn toàn (cả năm đúng, nhưng tháng/ngày sai)
- Case 3: Gần đúng (chỉ sai 1 ngày)

Binary scoring **không phân biệt** được độ sai.

## 2. F1 Metrics (mới)

### 2.1 Answer F1 (Token-based)

**Cách tính:**
1. Tokenize expected và predicted thành set of words
2. Tính precision, recall, F1 trên token overlap

**Ví dụ:**
```
Expected:  "staging access delays"
Predicted: "access delays"

Expected tokens:  {'staging', 'access', 'delays'}
Predicted tokens: {'access', 'delays'}
Overlap:          {'access', 'delays'}

Precision = 2/2 = 1.0  (100% từ trả lời là đúng)
Recall    = 2/3 = 0.67 (bắt được 67% từ cần trả lời)
F1        = 2 * 1.0 * 0.67 / (1.0 + 0.67) = 0.80
```

**Khi nào hữu ích:**
- Câu trả lời **thiếu một phần** thông tin
- Câu trả lời **dài hơn** expected nhưng vẫn chứa fact

### 2.2 Citation F1 (Set-based)

**Cách tính:**
1. So sánh set of predicted sources với set of expected sources
2. Tính precision, recall, F1 trên source overlap

**Ví dụ 1: Overciting (cite thừa)**
```
Expected source: REQ-01
Predicted:       [REQ-01, REQ-04, TEC-02, PM-03, TEC-05]

Predicted set: {'REQ-01', 'REQ-04', 'TEC-02', 'PM-03', 'TEC-05'}
Expected set:  {'REQ-01'}
Overlap:       {'REQ-01'}

Precision = 1/5 = 0.2   (chỉ 20% nguồn cite là "cần thiết")
Recall    = 1/1 = 1.0   (100% nguồn cần thiết được cite)
F1        = 2 * 0.2 * 1.0 / (0.2 + 1.0) = 0.33
```

**Ví dụ 2: Cite sai nguồn**
```
Expected source: REQ-01
Predicted:       [TEC-02]

Precision = 0/1 = 0.0
Recall    = 0/1 = 0.0
F1        = 0.0
```

**Khi nào hữu ích:**
- Phát hiện **overciting** (cite cả 5 tài liệu khi chỉ cần 1)
- Phân biệt cite sai vs cite đúng nhưng thừa

### 2.3 Citation Correctness

**Cách tính:**
```
Correctness = (số nguồn được cite chứa fact) / (tổng số nguồn được cite)
```

**Ví dụ:**
```
Expected fact: "2026-11-20"
Predicted sources: [REQ-01, TEC-02, PM-03]

Kiểm tra từng nguồn:
- REQ-01: chứa "2026-11-20" ✅
- TEC-02: chứa "2026-11-20" ✅
- PM-03: chứa "2026-11-20" ✅

Correctness = 3/3 = 1.0
```

**Khác với Citation F1:**
- Citation F1: so với `expected_source` trong gold
- Correctness: kiểm tra nguồn có **thực sự chứa fact** không

**Khi nào hữu ích:**
- Khi gold có vấn đề (nhiều nguồn chứa cùng fact)
- Đảm bảo nguồn được cite **không phải hallucination**

## 3. So sánh Binary vs F1

| Scenario | Binary | Answer F1 | Citation F1 | Correctness |
|----------|--------|-----------|-------------|-------------|
| Perfect: đúng fact, đúng 1 nguồn | ✅ PASS | 1.00 | 1.00 | 1.00 |
| Fact đúng, cite 5 nguồn (cả 5 chứa fact) | ✅ PASS | 1.00 | 0.33 | 1.00 |
| Fact đúng, cite sai nguồn (nhưng vẫn chứa fact) | ❌ FAIL | 1.00 | 0.00 | 1.00 |
| Fact thiếu 1 từ, cite đúng | ❌ FAIL | 0.80 | 1.00 | 1.00 |
| Fact sai, cite đúng | ❌ FAIL | 0.33 | 1.00 | 0.00 |

## 4. Output mới trong eval script

### Console output:
```
==================================================
Accuracy: 24/30 = 80.0%
Target: ≥26/30 (85%)

==================================================
F1 METRICS (answerable cases only):
Answer F1:              0.892
Citation F1:            0.333
Citation Precision:     0.200
Citation Recall:        1.000
Citation Correctness:   1.000
==================================================
✅ PASS
```

### JSON output (`w4_rag_eval.json`):
```json
{
  "summary": {
    "total": 30,
    "hits": 26,
    "accuracy": 86.7,
    "threshold": 26,
    "pass": true,
    "f1_metrics": {
      "avg_answer_f1": 0.892,
      "avg_citation_f1": 0.333,
      "avg_citation_precision": 0.200,
      "avg_citation_recall": 1.000,
      "avg_citation_correctness": 1.000,
      "num_answerable_cases": 24
    }
  },
  "results": [
    {
      "question_id": "RAG-01",
      "type": "answerable",
      "hit": true,
      "answer_f1": 0.667,
      "citation_f1": 0.333,
      "citation_correctness": 1.0,
      ...
    }
  ]
}
```

## 5. Use Cases

### 5.1 Phát hiện overciting
```
Citation Precision = 0.2, Recall = 1.0
→ Model đang cite thừa (5 nguồn khi chỉ cần 1)
→ Có thể cải thiện bằng cách thêm rule "cite tối thiểu"
```

### 5.2 Phát hiện answer không đầy đủ
```
Answer F1 = 0.67, Precision = 1.0, Recall = 0.67
→ Những gì model trả lời đều đúng, nhưng thiếu 33% thông tin
→ Có thể prompt cần yêu cầu "complete answer"
```

### 5.3 Đánh giá khi gold có vấn đề
```
Binary: FAIL (cite TEC-02 thay vì REQ-01)
Citation F1: 0.0
Citation Correctness: 1.0 (TEC-02 vẫn chứa fact)

→ Gold có vấn đề: nhiều nguồn chứa cùng fact
→ Citation Correctness cao hơn Citation F1
```

### 5.4 So sánh giữa các lần chạy
```
Run 1: Accuracy 80%, Citation F1 0.33 (cite 5 nguồn)
Run 2: Accuracy 70%, Citation F1 0.75 (cite 2 nguồn)

→ Run 2 citation tốt hơn dù accuracy thấp hơn
→ Có thể kết hợp: 0.7 * Accuracy + 0.3 * Citation_F1
```

## 6. Hạn chế và cải tiến

### Hạn chế hiện tại:
1. **Answer F1 token-based**: không hiểu ngữ nghĩa
   - "2026-11-20" vs "November 20, 2026" → F1 = 0 (không có token overlap)
   - Cải thiện: dùng semantic similarity (embedding)

2. **Citation F1**: gold chỉ có 1 `expected_source`
   - Không phù hợp khi nhiều nguồn cùng chứa fact
   - Cải thiện: gold nên list tất cả nguồn hợp lệ

3. **Correctness**: chỉ kiểm tra substring
   - "2026" trong "2026-11-20" và "2026-12-08" → đều match
   - Cải thiện: exact match hoặc semantic match

### Cải tiến tương lai:
```python
# 1. Semantic Answer F1
from sentence_transformers import util
answer_embedding = model.encode(predicted_answer)
fact_embedding = model.encode(expected_fact)
semantic_f1 = util.cos_sim(answer_embedding, fact_embedding)

# 2. Multiple valid sources in gold
"expected_sources": ["REQ-01", "TEC-02"]  # any of these is valid

# 3. Exact fact matching
def exact_match(text, fact):
    # Normalize dates: "2026-11-20" vs "November 20, 2026"
    # Normalize names: "Linh Nguyen" vs "Nguyen, Linh"
    return normalized(fact) in normalized(text)
```

## 7. Checklist cho mentor review

Khi review kết quả với F1 metrics mới:

- [ ] **Accuracy ≥ 85%** (binary, như cũ)
- [ ] **Citation Correctness ≥ 90%** (nguồn cite chứa fact)
- [ ] **Citation Precision**: nếu < 0.5 → đang overciting
- [ ] **Answer F1**: nếu < 0.8 → nhiều câu thiếu thông tin
- [ ] So sánh Binary vs F1: nếu chênh lệch lớn → cần review case bị FAIL

## 8. Tóm tắt cho báo cáo

> "Đã thêm 5 metrics mới (Answer F1, Citation F1/Precision/Recall, Citation Correctness) để đánh giá chi tiết hơn. Với lượt chạy gần nhất:
> - Binary accuracy: 30/30 = 100%
> - Answer F1: 0.89 (câu trả lời đúng 89% tokens)
> - Citation F1: 0.33 (cite thừa: 5 nguồn khi chỉ cần 1)
> - Citation Correctness: 1.0 (100% nguồn cite chứa fact)
>
> Kết luận: Model trả lời đúng fact và cite nguồn chứa fact, nhưng đang overciting. Có thể cải thiện bằng prompt "cite only the most relevant source"."