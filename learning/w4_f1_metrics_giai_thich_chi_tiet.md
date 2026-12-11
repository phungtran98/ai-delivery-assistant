# F1 Metrics — File giải thích để tự học

Đọc file này từ trên xuống. Mỗi phần có ví dụ **tính tay**.

Nguồn số liệu: `evidence/w4/w4_rag_eval.json` và `data/evaluation/rag_gold.json`.

---

## Phần 0 — Bạn đang chấm cái gì?

Mỗi câu hỏi W4 có 2 phần cần đúng:

| Phần | Ví dụ | Nghĩa |
|------|--------|------|
| **Answer / Fact** | `2026-11-20` | Nội dung trả lời đúng |
| **Citation / Source** | `REQ-01` | Nguồn tài liệu được trích dẫn |

Có 2 kiểu điểm:

1. **Binary (PASS/FAIL)** — đậu hay rớt
2. **F1 metrics** — đậu/rớt đến mức nào (thiếu, thừa, hay sai)

---

## Phần 1 — Binary là gì? Vì sao chưa đủ?

### Luật Binary (đơn giản)

- Có fact đúng trong câu trả lời
- Có ít nhất 1 nguồn được cite
- Nguồn thuộc đúng project
- Ít nhất 1 nguồn chứa fact

→ **PASS**. Thiếu 1 điều → **FAIL**.

### Hạn chế

| Case | Expected | Model trả | Binary |
|------|----------|-----------|--------|
| A | `2026-11-20` | `2026-11-20` | PASS |
| B | `2026-11-20` | `2026-11-21` | FAIL |
| C | `2026-11-20` | `2026-12-08` | FAIL |

Case B gần đúng hơn Case C, nhưng Binary coi giống nhau: đều FAIL.

→ Cần F1 để đo **mức độ đúng**.

---

## Phần 2 — Precision / Recall / F1 (học 1 lần, dùng mọi nơi)

### Định nghĩa bằng tiếng người

- **Precision** = trong những gì model **đưa ra**, bao nhiêu phần đúng?
- **Recall** = trong những gì **cần có**, model bắt được bao nhiêu?
- **F1** = cân bằng 2 số trên

### Công thức

```text
Precision = số đúng / số model đưa ra
Recall    = số đúng / số cần có
F1        = 2 × Precision × Recall / (Precision + Recall)
```

### Ví dụ đời thường (đi chợ)

Cần mua: **sữa, bánh, trứng** (3 món).

**Tình huống 1 — thiếu**

- Mua: sữa, bánh
- Đúng: 2
- Precision = 2/2 = 1.00 (mua gì cũng đúng)
- Recall = 2/3 = 0.67 (thiếu trứng)
- F1 = 2×1×0.67/(1+0.67) ≈ **0.80**

**Tình huống 2 — thừa**

- Cần: sữa
- Mua: sữa, kẹo, nước, snack, bánh
- Đúng: 1
- Precision = 1/5 = 0.20 (mua thừa)
- Recall = 1/1 = 1.00 (không thiếu món cần)
- F1 = 2×0.2×1/(0.2+1) ≈ **0.33**

Ghi nhớ:

- Precision thấp → **thừa / sai nhiều**
- Recall thấp → **thiếu**
- F1 thấp → một trong hai (hoặc cả hai) đang kém

---

## Phần 3 — Answer F1 (chấm câu trả lời theo từ)

### Cách tính trong code

1. Cắt expected và predicted thành tập từ (`tokenize`)
2. Lấy phần trùng (overlap)
3. Áp dụng Precision / Recall / F1

Code thật trong `scripts/evaluate_rag.py`:

```python
tokenize(text)  # tách thành set từ lowercase
calculate_f1(predicted_tokens, expected_tokens)
```

### Ví dụ A: RAG-01 (khớp hoàn toàn)

Gold:

- Câu hỏi: `What is the UAT sign-off date?`
- Expected fact: `2026-11-20`

Model trả: `2026-11-20`

```text
Expected tokens:  {2026, 11, 20}
Predicted tokens: {2026, 11, 20}
Overlap:          {2026, 11, 20}

Precision = 3/3 = 1.00
Recall    = 3/3 = 1.00
Answer F1 = 1.00
```

Khớp với `w4_rag_eval.json`: `answer_f1 = 1.0`.

### Ví dụ B: RAG-02 (có fact đúng nhưng câu dài hơn)

Gold expected fact: `2026-12-08`

Model trả: `The planned release date is 2026-12-08.`

```text
Expected tokens:  {2026, 12, 08}          → 3 từ
Predicted tokens: {the, planned, release, date, is, 2026, 12, 08} → 8 từ
Overlap:          {2026, 12, 08}          → 3 từ

Precision = 3/8 = 0.375   (nhiều từ thừa so với fact ngắn)
Recall    = 3/3 = 1.000   (không thiếu fact)
Answer F1 = 2×0.375×1/(0.375+1) ≈ 0.545
```

Khớp với eval: `answer_f1 ≈ 0.545`, `answer_precision = 0.375`, `answer_recall = 1.0`.

### Ý nghĩa Answer F1

| Tín hiệu | Nghĩa |
|----------|------|
| F1 cao | câu gần khớp expected |
| Precision cao, Recall thấp | nói đúng nhưng thiếu thông tin |
| Precision thấp, Recall cao | có fact đúng nhưng câu dài / nhiều từ thừa |
| F1 = 0 dù cùng nghĩa | vì chỉ so **token**, không hiểu nghĩa |

Ví dụ hạn chế:

`"2026-11-20"` vs `"November 20, 2026"` → có thể F1 = 0 (không trùng từ).

---

## Phần 4 — Citation F1 (chấm danh sách nguồn)

So sánh **ID nguồn**, không so chữ trong câu trả lời.

### Ví dụ: RAG-01 (overciting)

Gold expected source: `REQ-01`

Model cite:

```text
REQ-04, REQ-01, TEC-02, PM-03, TEC-05
```

```text
Expected set:  {REQ-01}
Predicted set: {REQ-04, REQ-01, TEC-02, PM-03, TEC-05}
Overlap:       {REQ-01}

Precision = 1/5 = 0.20   → chỉ 20% nguồn cite là "nguồn gold"
Recall    = 1/1 = 1.00   → đã cite đúng nguồn cần
Citation F1 = 2×0.2×1/(0.2+1) ≈ 0.33
```

Khớp eval: `citation_precision = 0.2`, `citation_recall = 1.0`, `citation_f1 ≈ 0.33`.

### Đọc nhanh

- Recall = 1.0 → **không bỏ sót** nguồn gold
- Precision = 0.2 → **cite thừa** (5 nguồn khi gold chỉ cần 1)
- Đây chính là **overciting** trong W4 của bạn

### Ví dụ cite sai hoàn toàn

```text
Expected: REQ-01
Predicted: TEC-02

Overlap = rỗng
Precision = 0
Recall = 0
Citation F1 = 0
```

---

## Phần 5 — Citation Correctness (khác Citation F1)

### Khác nhau chỗ nào?

| Metric | Hỏi câu gì? |
|--------|-------------|
| **Citation F1** | Có khớp `expected_source` trong gold không? |
| **Citation Correctness** | Nguồn được cite có **thật sự chứa fact** không? |

### Cách tính

```text
Correctness = (số nguồn cite có chứa fact) / (tổng số nguồn cite)
```

### Ví dụ RAG-01

Fact: `2026-11-20`  
Cite 5 nguồn. Eval ghi `citation_correctness = 1.0`

→ cả 5 nguồn đều chứa chuỗi `2026-11-20`.

### Trường hợp quan trọng cần nhớ

- Gold muốn `REQ-01`
- Model cite `TEC-02` (không khớp gold)
- Nhưng `TEC-02` vẫn chứa fact

Khi đó:

- Citation F1 = 0 (sai theo gold ID)
- Citation Correctness = 1 (nguồn vẫn chứa fact thật)

→ Correctness giúp phát hiện: **gold có thể quá chặt**, hoặc nhiều tài liệu cùng chứa 1 fact.

---

## Phần 6 — Nhìn 1 bảng là hiểu hết

| Tình huống | Binary | Answer F1 | Citation F1 | Correctness |
|---|---|---|---|---|
| Đúng fact, cite đúng 1 nguồn | PASS | 1.00 | 1.00 | 1.00 |
| Đúng fact, cite 5 nguồn (đều có fact) | PASS | 1.00 | 0.33 | 1.00 |
| Đúng fact, cite nguồn khác gold nhưng vẫn có fact | FAIL* | cao | 0.00 | 1.00 |
| Thiếu 1 từ, cite đúng | FAIL | ~0.80 | 1.00 | 1.00 |
| Fact sai, cite đúng | FAIL | thấp | 1.00 | 0.00 |

\* Trong code W4 hiện tại, hit không bắt buộc khớp đúng `expected_source`; hit cần nguồn thuộc project và có chứa fact. `source_match` chỉ để tham khảo.

### Nhớ 1 câu

- **Binary**: đậu hay rớt?
- **F1**: rớt vì thiếu, vì thừa, hay vì sai hoàn toàn?

---

## Phần 7 — Đọc số tổng hợp trong báo cáo W4 của bạn

Từ `evidence/w4/w4_rag_eval.json`:

```text
Binary accuracy:        30/30 = 100%
Answer F1 (avg):        0.664
Citation F1 (avg):      0.333
Citation Precision:     0.200
Citation Recall:        1.000
Citation Correctness:   1.000
```

### Giải thích bằng tiếng người

1. **Binary 100%** → mọi case đều PASS theo luật hit
2. **Answer F1 0.66** → fact thường đúng, nhưng câu trả lời thường dài hơn expected fact ngắn → Precision bị kéo xuống
3. **Citation Recall 1.0** → hầu như luôn cite được nguồn gold
4. **Citation Precision 0.2** → thường cite 5 nguồn, trong khi gold chỉ 1 → overciting
5. **Correctness 1.0** → nguồn được cite đều có fact, không phải bịa nguồn

**Kết luận thực tế:** model trả lời đúng và cite nguồn có fact, nhưng đang cite thừa.

---

## Phần 8 — Bảng nhớ nhanh (in ra dán bàn)

| Metric | Nhớ 1 câu |
|--------|-----------|
| Answer F1 | câu trả lời khớp expected bao nhiêu phần (theo từ) |
| Citation Precision | trong các nguồn cite, bao nhiêu % là nguồn gold |
| Citation Recall | nguồn gold có được cite không |
| Citation F1 | cân bằng Precision + Recall của citation |
| Citation Correctness | nguồn cite có thật chứa fact không |

---

## Phần 9 — Tự kiểm tra trong 5 phút

Mở `evidence/w4/w4_rag_eval.json`, tìm `RAG-01`, tự trả lời:

1. Expected fact là gì? Predicted answer là gì?
2. Answer F1 bằng bao nhiêu? Vì sao?
3. Expected source là gì? Predicted sources có mấy cái?
4. Citation Precision / Recall / F1 là bao nhiêu?
5. Correctness = 1.0 nghĩa là gì?

Nếu trả lời được 5 câu này → bạn đã hiểu F1 đủ để giải thích cho mentor.

---

## Phần 10 — File liên quan

| File | Dùng để làm gì |
|------|----------------|
| `learning/f1_metrics_explanation.md` | bản tóm tắt kỹ thuật |
| `learning/f1_metrics_giai_thich_chi_tiet.md` | bản này (học hiểu) |
| `scripts/test_f1_metrics.py` | chạy thử tính F1 |
| `scripts/evaluate_rag.py` | chấm thật trên 30 case |
| `evidence/w4/w4_rag_eval.json` | kết quả số liệu mới nhất |
