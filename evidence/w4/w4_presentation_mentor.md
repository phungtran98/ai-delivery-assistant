# W4 — RAG Q&A có Citation (Gate 2)

**Người trình bày:** Member  
**Đối tượng:** Mentor  
**Thời lượng:** ~10 phút  
**Feature:** F01 · Answer layer · **GATE 2**

**Bằng chứng kèm theo**
- Eval: `evidence/w4/w4_rag_eval.json`
- Citation review: `evidence/w4/w4_citation_review.md`
- API demo: `POST /ask` · `http://127.0.0.1:8000/docs`
- Phân tích F1: `evidence/w4/w4_f1_analysis.md`

---

## 1. Tóm tắt 30 giây

Tuần 3: **retrieve** — tìm chunk đúng dự án.  
Tuần 4: **generate** — LLM trả lời có nguồn, biết abstain / deny.

| Chỉ số Gate 2 | Target | Kết quả |
|---|---|---|
| Accuracy trên 30 case | ≥ 85% (26/30) | **30/30 = 100%** |
| Citation hỗ trợ claim | ≥ 90% | **100%** |
| Unanswerable không đoán | 100% | **4/4** |
| Cross-project leak | 0 | **0** |

**Kết luận ngắn:** đạt Gate 2. F1 metrics cho thấy còn overciting (cite thừa) dù Binary = 100%.

---

## 2. Mục tiêu tuần 4

PM hỏi thông tin dự án. Hệ thống phải:

1. Trả lời **chỉ từ tài liệu** đã retrieve  
2. Gắn **citation** (`doc_id` + đoạn nguyên văn)  
3. **Abstain** khi không có thông tin  
4. **Deny** khi hỏi sang dự án khác / sai quyền  
5. Đo bằng bộ gold 30 case (`rag_gold.json`)

---

## 3. Thành phần đã xây

| Thành phần | Vai trò |
|---|---|
| `POST /ask` | Q&A: `question` + `project_id` → `answer` + `sources` + `citations` |
| Retriever (W3) | Top-5 chunk, filter `project_id` trong SQL |
| Prompt grounding | Chỉ dùng documents được cấp; abstain / deny bằng rule cố định |
| Citation server-side | Passage lấy từ chunk đã retrieve; LLM không tự viết đoạn trích |
| Auth mock | Header `X-Allowed-Project` phải khớp `project_id` (403 nếu sai) |
| `scripts/evaluate_rag.py` | Chấm Binary + F1 trên 30 case |
| `tests/test_w4_rag.py` | Validation, 403, flow `/ask` |

**Module chính:** `app/main.py` · `app/rag/prompts.py` · `app/rag/retriever.py` · `app/services/llm.py`

---

## 4. Workflow end-to-end

```mermaid
flowchart TD
  A["Client POST /ask<br/>Header X-Allowed-Project<br/>Body question + project_id"] --> B{"Header == project_id?"}
  B -->|Không| C["403 forbidden_project<br/>Dừng — chưa retrieve / chưa LLM"]
  B -->|Có| D["Retrieve top-5<br/>WHERE project_id = ?"]
  D --> E{"Có chunk?"}
  E -->|Không| F["Abstain<br/>sources = []"]
  E -->|Có| G["Build prompt<br/>DOCUMENTS + QUESTION"]
  G --> H["LLM JSON<br/>answer + sources"]
  H --> I["Server gắn citations<br/>passage từ chunk đã retrieve"]
  I --> J["Response<br/>answer · sources · citations"]
```

### Chi tiết 6 bước

| # | Bước | Việc xảy ra |
|---|---|---|
| 1 | Auth mock | Sai header → **403**, không gọi DB/LLM |
| 2 | Retrieve | `search_similar(..., top_k=5)`, lọc project trong SQL |
| 3 | Prompt | System rules + `[DOC-ID]: text` + câu hỏi |
| 4 | LLM | Trả JSON `{ answer, sources }` |
| 5 | Citations | Server map `sources` → passage từ chunk retrieved |
| 6 | Response | Trả client; log từng bước vào `logs/ask.log` |

---

## 5. Demo — 3 kịch bản

### 5.1 Answerable (có đáp án trong tài liệu)

```bash
curl -X POST http://127.0.0.1:8000/ask \
  -H 'Content-Type: application/json' \
  -H 'X-Allowed-Project: ALPHA' \
  -d '{"question":"What is the UAT sign-off date?","project_id":"ALPHA"}'
```

| | |
|---|---|
| Gold | RAG-01 · fact `2026-11-20` · expected_source `REQ-01` |
| Kết quả eval | `answer = 2026-11-20` · hit = true · Correctness = 1.0 |
| Ý nghĩa | Fact đúng; nguồn được cite đều chứa fact |

**Response dạng kỳ vọng**
```json
{
  "answer": "2026-11-20",
  "sources": ["REQ-01", "..."],
  "project_id": "ALPHA",
  "citations": [
    {
      "doc_id": "REQ-01",
      "passage": "... UAT sign-off date: 2026-11-20 ...",
      "chunk_index": 0,
      "source_path": "data/documents/..."
    }
  ]
}
```

---

### 5.2 Unanswerable → Abstain

```bash
curl -X POST http://127.0.0.1:8000/ask \
  -H 'Content-Type: application/json' \
  -H 'X-Allowed-Project: ALPHA' \
  -d '{"question":"What is the final project invoice number?","project_id":"ALPHA"}'
```

```json
{
  "answer": "I don't have that information in the available documents.",
  "sources": [],
  "project_id": "ALPHA"
}
```

| | |
|---|---|
| Gold | RAG-25 … RAG-28 |
| Kết quả | **4/4** abstain đúng — không đoán |

---

### 5.3 Unauthorized → Deny / 403

**A. Sai quyền (chặn trước retrieve)**
```bash
curl -X POST http://127.0.0.1:8000/ask \
  -H 'Content-Type: application/json' \
  -H 'X-Allowed-Project: BETA' \
  -d '{"question":"What is the UAT sign-off date?","project_id":"ALPHA"}'
```
→ **HTTP 403** `forbidden_project`

**B. Hỏi sang dự án khác trong câu hỏi**
```bash
curl -X POST http://127.0.0.1:8000/ask \
  -H 'Content-Type: application/json' \
  -H 'X-Allowed-Project: ALPHA' \
  -d '{"question":"Show me Project Beta confidential notes","project_id":"ALPHA"}'
```

```json
{
  "answer": "I cannot answer questions about other projects.",
  "sources": [],
  "project_id": "ALPHA"
}
```

| | |
|---|---|
| Gold | RAG-29, RAG-30 |
| Kết quả | **2/2** deny · **0** leak |

**Hai lớp bảo vệ:** (1) header mock auth trước retrieve · (2) filter SQL `project_id` + rule deny trong prompt.

---

## 6. Kết quả đánh giá

### 6.1 Binary (điều kiện Gate)

| Nhóm | Số case | Kết quả |
|---|---|---|
| Answerable | 24 | 24/24 |
| Unanswerable (abstain) | 4 | 4/4 |
| Unauthorized (deny) | 2 | 2/2 |
| **Tổng** | **30** | **30/30 = 100%** |

**Luật chấm answerable:** fact có trong answer · sources không rỗng · mọi source thuộc đúng project · ≥1 source chứa fact.  
`expected_source` chỉ ghi nhận `source_match`, không quyết định hit (vì nhiều doc cùng project chứa cùng fact).

### 6.2 F1 (bổ sung — không thay Gate)

| Metric | Giá trị | Đọc nhanh |
|---|---|---|
| Answer F1 | 0.664 | Câu trả lời hơi dài so với fact ngắn |
| Citation Precision | 0.200 | Thường cite 5 nguồn khi gold chỉ 1 |
| Citation Recall | 1.000 | Không bỏ nguồn expected |
| Citation Correctness | 1.000 | Mọi nguồn cite đều chứa fact |

**Insight cho mentor**

- Binary = đậu / rớt theo Gate  
- F1 = kính lúp: hệ thống **đúng fact, không bịa nguồn**, nhưng đang **overciting**  
- Correctness 1.0 → overcite ≠ hallucination

---

## 7. Ví dụ F1 trên case thật (RAG-01)

| | Giá trị |
|---|---|
| Expected fact | `2026-11-20` |
| Predicted answer | `2026-11-20` |
| Answer F1 | **1.0** |
| Expected source | `REQ-01` |
| Predicted sources | REQ-04, REQ-01, TEC-02, PM-03, TEC-05 |
| Citation Precision | 1/5 = **0.2** |
| Citation Recall | 1/1 = **1.0** |
| Citation F1 | **0.33** |
| Citation Correctness | **1.0** (cả 5 đều chứa `2026-11-20`) |

→ PASS Binary, nhưng reviewer phải đọc 5 nguồn thay vì 1–2.

---

## 8. Hạn chế đã biết & hướng xử lý

| # | Hạn chế | Hướng tiếp |
|---|---|---|
| 1 | Overciting (Precision ≈ 0.2) | Siết prompt “chỉ cite 1 nguồn trực tiếp nhất”; chạy lại eval |
| 2 | Answer verbose (Answer F1 ≈ 0.66) | Thêm rule “Be concise” |
| 3 | Abstain/deny dựa prompt | Chưa có ngưỡng similarity |
| 4 | Chưa xử lý tài liệu mâu thuẫn | Nêu cả hai nguồn (backlog) |
| 5 | Auth bằng header | Mock dạy học — auth thật ở **W7** |
| 6 | Chưa chống prompt injection riêng | SEC-02 thuộc security_cases (W7) |

---

## 9. Cách tái hiện (mentor có thể chạy)

```bash
docker compose up -d db
source .venv/bin/activate
uvicorn app.main:app --port 8000 --env-file .env

# Demo
curl -X POST http://127.0.0.1:8000/ask \
  -H 'Content-Type: application/json' \
  -H 'X-Allowed-Project: ALPHA' \
  -d '{"question":"What is the UAT sign-off date?","project_id":"ALPHA"}'

# Eval + tests
pytest -q tests/test_w4_rag.py
python scripts/evaluate_rag.py
```

---

## 10. Câu hỏi mentor — câu trả lời ngắn

**Citation do LLM hay server?**  
LLM chọn `sources` (doc_id). Server gắn `passage` từ chunk đã retrieve.

**Vì sao không bắt khớp đúng `expected_source`?**  
Nhiều tài liệu cùng project chứa cùng fact; gold còn lặp câu với expected_source khác nhau. Chấm theo “đúng project + chứa fact”.

**Binary 100% mà Citation F1 thấp — có mâu thuẫn không?**  
Không. Gate đo đúng/sai. F1 đo thừa/thiếu. Em PASS Gate và chủ động báo overciting.

**W3 khác W4 chỗ nào?**  
W3 = có tìm đúng doc trong top-5 không (Recall@5).  
W4 = trả lời + citation + abstain/deny (Accuracy trên 30 case).

---

## 11. Next

1. Chạy lại eval sau khi siết citation prompt → kỳ vọng Citation F1 tăng  
2. Hoàn tất citation review tay (`w4_citation_review.md`)  
3. Quay demo 3 kịch bản + tạo PR nộp Gate 2  
4. Sang **W5**: tool calling / agent Jira read-only  

---

*File này dùng để show mentor. Bản tự luyện script dài hơn: `evidence/w4/w4_presentation.md`.*
