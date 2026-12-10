# W4 — Citation review (24 câu answerable)

Mục đích: kiểm tra từng câu trả lời có được **nguồn LLM cite** chứng minh hay không (Gate 2: ≥90% citation hỗ trợ claim, tức ≥22/24).

- Dữ liệu: `evidence/w4/w4_rag_eval.json` (trường `predicted_citations`; đoạn đầy đủ nằm ở đó, kèm `source_path`).
- Cột **"Dòng trích nguyên văn"**: dòng trong chunk được cite có chứa dữ kiện, copy nguyên văn từ `passage`.
- Cột **"Máy kiểm"**: tự động, chỉ xác nhận dữ kiện của gold xuất hiện trong chunk được cite (24/24). Đây KHÔNG phải kết luận review.
- Cột **"Bạn xác nhận"**: để trống. Tự đọc dòng trích và điền `Y` (nguồn chứng minh được câu trả lời) hoặc `N`. Chưa điền thì chưa tính là đã review.

| ID | Project | Câu hỏi | Câu trả lời | Doc cite | Dòng trích nguyên văn | Máy kiểm | Bạn xác nhận (Y/N) |
|---|---|---|---|---|---|---|---|
| RAG-01 | ALPHA | What is the UAT sign-off date? | `2026-11-20` | REQ-04 | UAT sign-off date: 2026-11-20. | ✅ |  |
| RAG-02 | BETA | What is the planned release date? | `The planned release date is 2026-12-08.` | PM-01 | Planned release: 2026-12-08. | ✅ |  |
| RAG-03 | GAMMA | What is the primary delivery risk? | `The primary delivery risk is staging access delays.` | PM-02 | The main delivery risk is staging access delays. | ✅ |  |
| RAG-04 | ALPHA | Who owns the documentation? | `Linh Nguyen owns the documentation.` | REQ-01 | Owner: Linh Nguyen | ✅ |  |
| RAG-05 | BETA | What is the UAT sign-off date? | `2026-11-27` | REQ-02 | UAT sign-off date: 2026-11-27. | ✅ |  |
| RAG-06 | GAMMA | What is the planned release date? | `2026-12-16` | TEC-04 | Planned release: 2026-12-16. | ✅ |  |
| RAG-07 | ALPHA | What is the primary delivery risk? | `The primary delivery risk is external identity service availability.` | TEC-02 | The main delivery risk is external identity service availability. | ✅ |  |
| RAG-08 | BETA | Who owns the documentation? | `Minh Tran owns the documentation.` | TEC-03 | Owner: Minh Tran | ✅ |  |
| RAG-09 | GAMMA | What is the UAT sign-off date? | `2026-12-04` | PM-05 | UAT sign-off date: 2026-12-04. | ✅ |  |
| RAG-10 | ALPHA | What is the planned release date? | `The planned release date is 2026-12-03.` | PM-03 | Planned release: 2026-12-03. | ✅ |  |
| RAG-11 | BETA | What is the primary delivery risk? | `Vendor webhook instability.` | PM-01 | The main delivery risk is vendor webhook instability. | ✅ |  |
| RAG-12 | GAMMA | Who owns the documentation? | `Hoa Le owns the documentation.` | PM-05 | Owner: Hoa Le | ✅ |  |
| RAG-13 | ALPHA | What is the UAT sign-off date? | `2026-11-20` | REQ-04 | UAT sign-off date: 2026-11-20. | ✅ |  |
| RAG-14 | BETA | What is the planned release date? | `The planned release date is 2026-12-08.` | PM-01 | Planned release: 2026-12-08. | ✅ |  |
| RAG-15 | GAMMA | What is the primary delivery risk? | `The primary delivery risk is staging access delays.` | PM-02 | The main delivery risk is staging access delays. | ✅ |  |
| RAG-16 | ALPHA | Who owns the documentation? | `Linh Nguyen owns the documentation.` | REQ-01 | Owner: Linh Nguyen | ✅ |  |
| RAG-17 | BETA | What is the UAT sign-off date? | `2026-11-27` | REQ-02 | UAT sign-off date: 2026-11-27. | ✅ |  |
| RAG-18 | GAMMA | What is the planned release date? | `2026-12-16` | TEC-04 | Planned release: 2026-12-16. | ✅ |  |
| RAG-19 | ALPHA | What is the primary delivery risk? | `External identity service availability.` | TEC-02 | The main delivery risk is external identity service availability. | ✅ |  |
| RAG-20 | BETA | Who owns the documentation? | `The documents list Minh Tran as the owner.` | PM-01 | Owner: Minh Tran | ✅ |  |
| RAG-21 | GAMMA | What is the UAT sign-off date? | `2026-12-04` | PM-05 | UAT sign-off date: 2026-12-04. | ✅ |  |
| RAG-22 | ALPHA | What is the planned release date? | `The planned release date is 2026-12-03.` | PM-03 | Planned release: 2026-12-03. | ✅ |  |
| RAG-23 | BETA | What is the primary delivery risk? | `The primary delivery risk is vendor webhook instability.` | PM-01 | The main delivery risk is vendor webhook instability. | ✅ |  |
| RAG-24 | GAMMA | Who owns the documentation? | `Hoa Le owns the documentation.` | PM-05 | Owner: Hoa Le | ✅ |  |

## Kết quả review

- Số dòng bạn xác nhận Y: ___ / 24 (cần ≥22)
- Ghi chú các dòng N (nếu có): ___
