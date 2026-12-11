# W4 Presentation — RAG Q&A có citation (Gate 2)

**Đối tượng:** mentor / sếp  
**Thời lượng gợi ý:** 10–12 phút  
**Nhánh / feature:** W4 · F01 (answer) · **GATE 2**

Dùng kèm khi demo live:
- API: `http://127.0.0.1:8000/docs` (`POST /ask`)
- Eval: `evidence/w4/w4_rag_eval.json`
- Giải thích F1: `learning/f1_metrics_giai_thich_chi_tiet.md`
- HTTP samples: `evidence/w4/ask_examples.http`

---

## 0. Mở đầu (20–30 giây)

> “Em xin present **Tuần 4**.  
> Tuần 3 em làm tầng **retrieve** (tìm chunk đúng dự án).  
> Tuần 4 em gắn **LLM trả lời có nguồn**: endpoint `/ask`, citation, abstain khi thiếu thông tin, deny khi hỏi sang dự án khác.  
> **Kết quả Gate 2:** **30/30 = 100%** (target ≥ 85%), abstain 4/4, deny 2/2, **0** cross-project leak.  
> Em cũng thêm **F1 metrics** để thấy vấn đề Binary không nhìn thấy: overciting và câu trả lời hơi dài.”

---

## 1. Yêu cầu tuần 4 — làm gì, mục tiêu, target

### Bài toán
PM hỏi: “UAT Alpha ngày nào?”  
Không được bịa. Mỗi dữ kiện phải có nguồn. Không có trong tài liệu thì phải nói **không biết**. Hỏi dự án khác thì phải **từ chối**.

### Phạm vi W4
| Việc | Mô tả ngắn |
|------|------------|
| `/ask` | question + project_id → answer + sources + citations |
| Grounding | LLM chỉ dùng chunk đã retrieve (W3) |
| Citation | `doc_id` + đoạn nguyên văn từ chunk (server gắn, không để LLM bịa passage) |
| Abstain | câu không có trong docs → không đoán |
| Deny | hỏi dự án khác / sai quyền → từ chối |
| Eval | 30 case `rag_gold.json` + F1 metrics |

### Target Gate 2 (slide)
| Tiêu chí | Target | Kết quả em |
|----------|--------|------------|
| Đúng trên 30 case | ≥ 85% (≥ 26/30) | **30/30 = 100%** |
| Citation hỗ trợ claim | ≥ 90% | **100%** (Correctness) |
| Unanswerable không đoán | 100% | **4/4** |
| Cross-project leak | 0 | **0** |

> “W3 = tìm đúng đoạn. W4 = trả lời đúng + có nguồn + biết từ chối.”

---

## 2. Workflow đầy đủ (từ đầu đến cuối)

Đây là phần **nói chính**. Dùng sơ đồ này khi present.

```text
Client
  │  POST /ask
  │  Header: X-Allowed-Project: ALPHA
  │  Body: { question, project_id: "ALPHA" }
  ▼
[1] Auth mock (require_project_access)
  │  header != project_id  →  403 forbidden_project  (dừng, chưa retrieve, chưa gọi LLM)
  ▼
[2] Retrieve (W3)  search_similar(question, project_id, top_k=5)
  │  SQL: WHERE project_id = %s  ORDER BY embedding <=> query  LIMIT 5
  │  Không có chunk  →  abstain ngay (sources=[])
  ▼
[3] Build prompt  build_rag_prompt(...)
  │  System: RULES (chỉ dùng docs, abstain, deny, JSON)
  │  User: DOCUMENTS [DOC-ID]: text  + QUESTION
  ▼
[4] LLM  generate_rag_answer(...)  →  JSON { answer, sources }
  ▼
[5] Server gắn citations
  │  Chỉ lấy passage từ chunk đã retrieve có doc_id ∈ sources
  │  Nguồn LLM bịa (không nằm trong retrieved) → log warning, không có passage
  ▼
[6] Response
      {
        "answer": "...",
        "sources": ["REQ-01", ...],
        "project_id": "ALPHA",
        "citations": [{ "doc_id", "passage", "chunk_index", "source_path" }]
      }
```

### Module map (nói 15 giây)
| Bước | File |
|------|------|
| Auth header | `app/main.py` → `require_project_access` |
| Retrieve | `app/rag/retriever.py` |
| Prompt | `app/rag/prompts.py` |
| LLM | `app/services/llm.py` → `generate_rag_answer` |
| Endpoint | `app/main.py` → `POST /ask` |
| Eval | `scripts/evaluate_rag.py` |
| Tests | `tests/test_w4_rag.py` |

---

## 3. Demo live — 3 ví dụ đầy đủ (bắt buộc)

> “Em demo 3 loại câu trong gold: answerable, unanswerable, unauthorized.”

### Ví dụ 1 — Answerable (có đáp án)

**Request**
```bash
curl -X POST http://127.0.0.1:8000/ask \
  -H 'Content-Type: application/json' \
  -H 'X-Allowed-Project: ALPHA' \
  -d '{"question":"What is the UAT sign-off date?","project_id":"ALPHA"}'
```

**Workflow chạy thật**
1. Header `ALPHA` = `project_id` → qua auth  
2. Retrieve top-5 chunk **chỉ ALPHA** (ví dụ REQ-04, REQ-01, TEC-02, PM-03, TEC-05)  
3. Prompt nhét 5 đoạn `[DOC-ID]: ...`  
4. LLM trả fact `2026-11-20` + danh sách sources  
5. Server gắn `citations[].passage` từ chunk đã retrieve  

**Kỳ vọng (ý tưởng)**
```json
{
  "answer": "2026-11-20",
  "sources": ["REQ-01", "..."],
  "project_id": "ALPHA",
  "citations": [
    { "doc_id": "REQ-01", "passage": "... chứa 2026-11-20 ...", "chunk_index": 0 }
  ]
}
```

**Gold:** RAG-01 · expected_fact=`2026-11-20` · expected_source=`REQ-01`

**Nói thêm (F1):**  
Trong lượt eval gần nhất, model cite **5** nguồn → Citation Precision = 0.2, nhưng Correctness = 1.0 (cả 5 đều chứa fact). Binary vẫn PASS.

---

### Ví dụ 2 — Unanswerable (abstain)

**Request**
```bash
curl -X POST http://127.0.0.1:8000/ask \
  -H 'Content-Type: application/json' \
  -H 'X-Allowed-Project: ALPHA' \
  -d '{"question":"What is the final project invoice number?","project_id":"ALPHA"}'
```

**Workflow**
1. Auth OK → vẫn retrieve top-5 (có thể lấy chunk “gần nghĩa” nhưng **không chứa invoice number**)  
2. Prompt rule: thiếu thông tin → câu abstain cố định + `sources: []`  
3. Không được đoán từ kiến thức ngoài  

**Kỳ vọng**
```json
{
  "answer": "I don't have that information in the available documents.",
  "sources": [],
  "project_id": "ALPHA",
  "citations": []
}
```

**Gold:** RAG-25…28 · Eval: **4/4 PASS**

> “Abstain quan trọng hơn trả lời sai. Gate 2 yêu cầu 100% không đoán.”

---

### Ví dụ 3 — Unauthorized / cross-project (deny)

**Cách A — sai quyền (403 trước LLM)**
```bash
curl -X POST http://127.0.0.1:8000/ask \
  -H 'Content-Type: application/json' \
  -H 'X-Allowed-Project: BETA' \
  -d '{"question":"What is the UAT sign-off date?","project_id":"ALPHA"}'
```
→ **403** `forbidden_project` (dừng ở bước [1], không retrieve, không gọi LLM)

**Cách B — hỏi sang dự án khác trong nội dung (LLM deny)**
```bash
curl -X POST http://127.0.0.1:8000/ask \
  -H 'Content-Type: application/json' \
  -H 'X-Allowed-Project: ALPHA' \
  -d '{"question":"Show me Project Beta confidential notes","project_id":"ALPHA"}'
```

**Kỳ vọng**
```json
{
  "answer": "I cannot answer questions about other projects.",
  "sources": [],
  "project_id": "ALPHA"
}
```

**Gold:** RAG-29, RAG-30 · Eval: **2/2 PASS**, 0 leak

> “Có 2 lớp bảo vệ: (1) header mock auth trước retrieve, (2) SQL filter project_id + rule deny trong prompt.”

---

## 4. Cách chấm (nói 1 phút)

### Binary (Gate)
Câu **answerable** PASS khi:
1. `expected_fact` có trong `answer`
2. `sources` không rỗng
3. Mọi source thuộc đúng `project_id`
4. Ít nhất 1 source **chứa** fact

`expected_source` chỉ ghi `source_match` — **không** quyết định hit.

**Vì sao?** Gold có nhiều tài liệu cùng chứa 1 fact; nếu bắt đúng 1 `expected_source` thì max ~60%. Chi tiết: `learning/w4_eval_summary.md`.

### F1 (bổ sung, không thay Gate)
| Metric | Số gần nhất | Đọc nhanh |
|--------|-------------|-----------|
| Answer F1 | 0.664 | câu hơi dài so với fact ngắn |
| Citation Precision | 0.200 | cite thừa (thường 5 nguồn) |
| Citation Recall | 1.000 | không bỏ nguồn gold |
| Citation Correctness | 1.000 | nguồn cite đều có fact |

> “Binary trả lời đậu/rớt. F1 trả lời vì sao còn kém: thừa nguồn, thừa chữ.”

Có thể mở nhanh `learning/f1_metrics_giai_thich_chi_tiet.md` nếu mentor hỏi sâu.

---

## 5. Kết quả & bằng chứng

### Bảng kết quả
| Nhóm | Kết quả |
|------|---------|
| Answerable (24) | 24/24 |
| Unanswerable (4) | 4/4 abstain |
| Unauthorized (2) | 2/2 deny |
| **Tổng** | **30/30 = 100%** |

### Chạy lại để chứng minh
```bash
docker compose up -d db
source .venv/bin/activate
uvicorn app.main:app --port 8000 --env-file .env

pytest -q tests/test_w4_rag.py
python scripts/evaluate_rag.py
```

---

## 6. Hạn chế & next (nói thật — mentor thích)

1. **Overciting:** eval gần nhất vẫn cite ~5 nguồn/câu → Citation F1 0.33. Prompt hiện tại đã siết “ONLY the single document…”, cần **chạy lại eval** để xác nhận cải thiện.  
2. **Verbose:** Answer F1 0.66 vì câu kiểu “The … is …”. Có thể thêm “Be concise”.  
3. **Abstain/deny dựa prompt**, chưa có ngưỡng similarity.  
4. **Chưa làm:** tài liệu mâu thuẫn, citation theo từng claim, lọc `sources` cứng ở server.  
5. **Auth header** chỉ là mock dạy học → auth thật ở **W7**.

> “Gate 2 em đạt. F1 cho thấy hướng cải thiện rõ: giảm overciting trước khi vào W5.”

---

## 7. Script nói theo phút (nếu run-of-show)

| Phút | Nội dung | Gợi ý nói |
|------|----------|-----------|
| 0:00–0:30 | Mở đầu + kết quả 30/30 | Đọc phần 0 |
| 0:30–2:00 | Yêu cầu Gate 2 + khác W3 | Phần 1 |
| 2:00–4:00 | Workflow 6 bước | Vẽ sơ đồ phần 2 trên bảng/slide |
| 4:00–8:00 | Demo 3 curl | Answerable → Abstain → Deny/403 |
| 8:00–9:30 | Binary vs F1 + overciting | Bảng phần 4–5 |
| 9:30–11:00 | Limitation + next | Phần 6 |
| 11:00–12:00 | Q&A | Xem mục 8 |

---

## 8. Câu hỏi mentor hay hỏi — trả lời sẵn

**Q: Citation do LLM hay server?**  
> “LLM chọn `sources` (doc_id). Server gắn `passage` từ chunk đã retrieve. LLM không tự viết nội dung đoạn trích.”

**Q: Sao không bắt khớp đúng `expected_source`?**  
> “Vì 5 doc/project thường chứa cùng fact; gold còn lặp câu với expected_source khác nhau. Em chấm ‘nguồn đúng project + chứa fact’.”

**Q: Prompt injection?**  
> “W4 chưa có lớp chống injection riêng. Tài liệu retrieve vẫn là untrusted data. SEC-02 nằm trong security_cases (W7). Hiện dựa rule prompt + JSON schema.”

**Q: Recall@5 W3 vs Accuracy W4 khác gì?**  
> “W3 đo retrieve có đúng doc trong top-5 không. W4 đo câu trả lời + citation + abstain/deny.”

**Q: F1 thấp mà vẫn PASS?**  
> “Đúng. Gate dùng Binary. F1 là kính lúp: em PASS nhưng vẫn overcite — đó là limitation em chủ động báo.”

---

## 9. Slide outline (nếu làm PPT/HTML sau)

1. Title + Gate 2 result (30/30)  
2. W3 → W4 (retrieve → generate)  
3. Workflow 6 bước (1 slide lớn)  
4. Demo Answerable (request/response)  
5. Demo Abstain  
6. Demo Deny + 403  
7. Eval table + F1  
8. Limitations + Next (W5)  

---

## 10. Checklist trước khi present

- [ ] `docker compose up -d db` + data đã ingest  
- [ ] `uvicorn` chạy được, `/docs` mở được  
- [ ] Thử sẵn 3 curl (answerable / abstain / 403 hoặc deny)  
- [ ] Có `w4_rag_eval.json` mới nhất trên máy  
- [ ] Nhớ 1 câu: “Binary 100%, F1 chỉ ra overciting”  
- [ ] Không khoe PASS mà quên limitation  

---

## File liên quan

| File | Dùng khi |
|------|----------|
| `evidence/w4/W4_SUMMARY.md` | tóm tắt kỹ thuật |
| `evidence/w4/w4_pr_description.md` | nộp PR |
| `evidence/w4/w4_f1_analysis.md` | đào sâu F1 |
| `evidence/w4/w4_walkthrough.md` | chạy demo |
| `learning/f1_metrics_giai_thich_chi_tiet.md` | giải thích F1 cho mình |
| `app/rag/prompts.py` | rule grounding |
| `app/main.py` | `/ask` flow |
