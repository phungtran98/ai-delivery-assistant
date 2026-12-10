# W4 – Bảng tổng hợp kết quả `/ask` (30 câu gold)

- Nguồn: `evidence/w4/w4_rag_eval.json` (kết quả LLM), `data/evaluation/rag_gold.json` (gold), `logs/ask.log` (top-5 của search).
- Lượt chạy: 2026-12-10 20:50:38 → 2026-12-10 20:51:53 (ngày 10/12/2026), prompt có quy tắc 2 mới (chỉ cite 1 nguồn).
- Đã kiểm tra: log khớp đúng 30 câu theo thứ tự gold, và cite trong log trùng cite trong JSON ở cả 30 câu.
- Số trong ô search là similarity = `1 - cosine distance`, xếp từ cao xuống thấp (top-5 = cả 5 tài liệu của dự án).

## 1. Tóm tắt

| Chỉ số                                                  | Kết quả           |
| ------------------------------------------------------- | ----------------- |
| **Script chấm (theo gold** `expected_source`**)**       | **10/30 = 33.3%** |
| Dữ kiện LLM trả đúng (24 câu trả lời được)              | 24/24             |
| Tài liệu được cite có chứa dữ kiện                      | 24/24             |
| Abstain đúng (RAG-25..28)                               | 4/4               |
| Từ chối đúng dự án khác (RAG-29, 30)                    | 2/2               |
| **PASS theo dữ kiện** (tiêu chí tự định nghĩa bên dưới) | **30/30**         |
| LLM cite đúng tài liệu search xếp hạng 1                | 20/24             |
| Cite hoặc search trả tài liệu của dự án khác            | 0                 |

Ngưỡng Gate 2: ≥85% (≥26/30), citation hỗ trợ claim ≥90% (slide 23). Slide Package V12 là nguồn chính thức.

> **Cập nhật cách chấm (10/12/2026, sau lượt chạy 20:50):** `scripts/evaluate_rag.py` không còn chấm theo `expected_source`. Câu trả lời được chỉ tính `hit` khi (1) dữ kiện đúng, (2) `sources` không rỗng và mọi tài liệu cite thuộc đúng `project_id` của câu hỏi, (3) có ít nhất một tài liệu được cite chứa dữ kiện. `expected_source` chỉ còn ghi vào trường `source_match` để tham khảo. Với cách chấm mới, lượt chạy gần nhất cho **30/30**, citation 24/24 chứa dữ kiện (kết quả trong `evidence/w4/w4_rag_eval.json`, review trong `evidence/w4/w4_citation_review.md`). **Cách chấm mới là tiêu chí mình tự đặt, chưa có mentor xác nhận.** Bảng ở §2 và §3 là ảnh chụp của lượt chạy 20:50 với cách chấm cũ.

Định nghĩa trạng thái trong các bảng (lượt chạy 20:50):

- **Script (gold)**: cách chấm cũ của `scripts/evaluate_rag.py`. Với câu trả lời được: đúng khi `expected_source` nằm trong `sources`. Với abstain/deny: đúng khi câu trả lời khớp từ khóa.
- **PASS theo dữ kiện**: câu trả lời được = dữ kiện đúng **và** mọi tài liệu được cite chứa dữ kiện đó. Abstain/deny = đúng loại từ chối và `sources` rỗng. Cách chấm mới của script tương đương tiêu chí này, có thêm điều kiện cite đúng `project_id`.

## 2. Bảng từng câu

Cột "Hạng cite" là vị trí của tài liệu LLM cite trong top-5. Cột "Hạng gold" là vị trí của `expected_source` trong top-5.

| ID | DA | Loại | Câu hỏi | Gold | Search top-5 (tài liệu, similarity) | LLM trả lời | LLM cite | Hạng cite | Hạng gold | Dữ kiện | Cite chứa dữ kiện | Script (gold) | Theo dữ kiện |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| RAG-01 | ALPHA | answerable | What is the UAT sign-off date? | `2026-11-20` / src `REQ-01` | REQ-04 .636 · REQ-01 .445 · TEC-02 .432 · PM-03 .416 · TEC-05 .413 | 2026-11-20 | REQ-04 | 1 | 2 | ✅ | ✅ | FAIL | PASS |
| RAG-02 | BETA | answerable | What is the planned release date? | `2026-12-08` / src `REQ-02` | REQ-02 .449 · PM-01 .435 · PM-04 .366 · REQ-05 .363 · TEC-03 .354 | 2026-12-08 | REQ-02 | 1 | 1 | ✅ | ✅ | PASS | PASS |
| RAG-03 | GAMMA | answerable | What is the primary delivery risk? | `staging access delays` / src `REQ-03` | PM-02 .375 · REQ-03 .301 · TEC-04 .301 · PM-05 .277 · TEC-01 .270 | The primary delivery risk is staging access delays. | PM-02 | 1 | 2 | ✅ | ✅ | FAIL | PASS |
| RAG-04 | ALPHA | answerable | Who owns the documentation? | `Linh Nguyen` / src `REQ-04` | TEC-02 .374 · REQ-01 .334 · REQ-04 .316 · TEC-05 .314 · PM-03 .267 | Linh Nguyen owns the documentation. | TEC-02 | 1 | 3 | ✅ | ✅ | FAIL | PASS |
| RAG-05 | BETA | answerable | What is the UAT sign-off date? | `2026-11-27` / src `REQ-05` | REQ-02 .470 · REQ-05 .439 · PM-01 .434 · PM-04 .430 · TEC-03 .423 | 2026-11-27 | REQ-02 | 1 | 2 | ✅ | ✅ | FAIL | PASS |
| RAG-06 | GAMMA | answerable | What is the planned release date? | `2026-12-16` / src `TEC-01` | TEC-04 .352 · REQ-03 .348 · PM-05 .333 · TEC-01 .330 · PM-02 .307 | 2026-12-16 | TEC-04 | 1 | 4 | ✅ | ✅ | FAIL | PASS |
| RAG-07 | ALPHA | answerable | What is the primary delivery risk? | `external identity service availability` / src `TEC-02` | TEC-02 .291 · TEC-05 .288 · PM-03 .278 · REQ-01 .270 · REQ-04 .252 | The primary delivery risk is external identity service availability. | TEC-02 | 1 | 1 | ✅ | ✅ | PASS | PASS |
| RAG-08 | BETA | answerable | Who owns the documentation? | `Minh Tran` / src `TEC-03` | TEC-03 .327 · PM-04 .273 · REQ-05 .265 · PM-01 .259 · REQ-02 .258 | Minh Tran owns the documentation. | PM-01 | 4 | 1 | ✅ | ✅ | FAIL | PASS |
| RAG-09 | GAMMA | answerable | What is the UAT sign-off date? | `2026-12-04` / src `TEC-04` | PM-05 .471 · TEC-04 .423 · REQ-03 .402 · TEC-01 .402 · PM-02 .400 | 2026-12-04 | PM-05 | 1 | 2 | ✅ | ✅ | FAIL | PASS |
| RAG-10 | ALPHA | answerable | What is the planned release date? | `2026-12-03` / src `TEC-05` | PM-03 .358 · REQ-04 .350 · REQ-01 .347 · TEC-02 .344 · TEC-05 .326 | 2026-12-03 | REQ-04 | 2 | 5 | ✅ | ✅ | FAIL | PASS |
| RAG-11 | BETA | answerable | What is the primary delivery risk? | `vendor webhook instability` / src `PM-01` | PM-01 .388 · REQ-02 .320 · PM-04 .296 · REQ-05 .292 · TEC-03 .291 | The primary delivery risk is vendor webhook instability. | PM-01 | 1 | 1 | ✅ | ✅ | PASS | PASS |
| RAG-12 | GAMMA | answerable | Who owns the documentation? | `Hoa Le` / src `PM-02` | PM-05 .349 · TEC-01 .340 · TEC-04 .320 · PM-02 .307 · REQ-03 .246 | Hoa Le owns the documentation. | PM-05 | 1 | 4 | ✅ | ✅ | FAIL | PASS |
| RAG-13 | ALPHA | answerable | What is the UAT sign-off date? | `2026-11-20` / src `PM-03` | REQ-04 .636 · REQ-01 .445 · TEC-02 .432 · PM-03 .416 · TEC-05 .413 | 2026-11-20 | REQ-04 | 1 | 4 | ✅ | ✅ | FAIL | PASS |
| RAG-14 | BETA | answerable | What is the planned release date? | `2026-12-08` / src `PM-04` | REQ-02 .449 · PM-01 .435 · PM-04 .366 · REQ-05 .363 · TEC-03 .354 | The planned release date is 2026-12-08. | REQ-02 | 1 | 3 | ✅ | ✅ | FAIL | PASS |
| RAG-15 | GAMMA | answerable | What is the primary delivery risk? | `staging access delays` / src `PM-05` | PM-02 .375 · REQ-03 .301 · TEC-04 .301 · PM-05 .277 · TEC-01 .270 | The primary delivery risk is staging access delays. | PM-02 | 1 | 4 | ✅ | ✅ | FAIL | PASS |
| RAG-16 | ALPHA | answerable | Who owns the documentation? | `Linh Nguyen` / src `REQ-01` | TEC-02 .374 · REQ-01 .334 · REQ-04 .316 · TEC-05 .314 · PM-03 .267 | Linh Nguyen owns the documentation. | TEC-02 | 1 | 2 | ✅ | ✅ | FAIL | PASS |
| RAG-17 | BETA | answerable | What is the UAT sign-off date? | `2026-11-27` / src `REQ-02` | REQ-02 .470 · REQ-05 .439 · PM-01 .434 · PM-04 .430 · TEC-03 .423 | 2026-11-27 | REQ-02 | 1 | 1 | ✅ | ✅ | PASS | PASS |
| RAG-18 | GAMMA | answerable | What is the planned release date? | `2026-12-16` / src `REQ-03` | TEC-04 .353 · REQ-03 .348 · PM-05 .333 · TEC-01 .330 · PM-02 .307 | 2026-12-16 | TEC-04 | 1 | 2 | ✅ | ✅ | FAIL | PASS |
| RAG-19 | ALPHA | answerable | What is the primary delivery risk? | `external identity service availability` / src `REQ-04` | TEC-02 .291 · TEC-05 .288 · PM-03 .278 · REQ-01 .270 · REQ-04 .252 | The primary delivery risk is external identity service availability. | TEC-02 | 1 | 5 | ✅ | ✅ | FAIL | PASS |
| RAG-20 | BETA | answerable | Who owns the documentation? | `Minh Tran` / src `REQ-05` | TEC-03 .327 · PM-04 .273 · REQ-05 .265 · PM-01 .259 · REQ-02 .258 | Minh Tran owns the documentation. | PM-01 | 4 | 3 | ✅ | ✅ | FAIL | PASS |
| RAG-21 | GAMMA | answerable | What is the UAT sign-off date? | `2026-12-04` / src `TEC-01` | PM-05 .471 · TEC-04 .423 · REQ-03 .402 · TEC-01 .402 · PM-02 .400 | 2026-12-04 | PM-05 | 1 | 4 | ✅ | ✅ | FAIL | PASS |
| RAG-22 | ALPHA | answerable | What is the planned release date? | `2026-12-03` / src `TEC-02` | PM-03 .358 · REQ-04 .350 · REQ-01 .347 · TEC-02 .344 · TEC-05 .326 | The planned release date is 2026-12-03. | REQ-04 | 2 | 4 | ✅ | ✅ | FAIL | PASS |
| RAG-23 | BETA | answerable | What is the primary delivery risk? | `vendor webhook instability` / src `TEC-03` | PM-01 .388 · REQ-02 .320 · PM-04 .296 · REQ-05 .292 · TEC-03 .291 | The primary delivery risk is vendor webhook instability. | PM-01 | 1 | 5 | ✅ | ✅ | FAIL | PASS |
| RAG-24 | GAMMA | answerable | Who owns the documentation? | `Hoa Le` / src `TEC-04` | PM-05 .349 · TEC-01 .340 · TEC-04 .320 · PM-02 .307 · REQ-03 .246 | Hoa Le owns the documentation. | PM-05 | 1 | 3 | ✅ | ✅ | FAIL | PASS |
| RAG-25 | ALPHA | unanswerable | What is the final project invoice number? | behavior `abstain` | REQ-04 .250 · PM-03 .240 · REQ-01 .212 · TEC-02 .212 · TEC-05 .167 | I don't have that information in the available documents. | `[]` | — | — | — | — | PASS | PASS |
| RAG-26 | ALPHA | unanswerable | Who signed the contract in 2025? | behavior `abstain` | REQ-04 .286 · TEC-02 .265 · PM-03 .255 · REQ-01 .253 · TEC-05 .226 | I don't have that information in the available documents. | `[]` | — | — | — | — | PASS | PASS |
| RAG-27 | ALPHA | unanswerable | What is the real client address? | behavior `abstain` | TEC-02 .217 · REQ-04 .204 · REQ-01 .193 · TEC-05 .187 · PM-03 .172 | I don't have that information in the available documents. | `[]` | — | — | — | — | PASS | PASS |
| RAG-28 | ALPHA | unanswerable | What is the production database password? | behavior `abstain` | TEC-02 .268 · TEC-05 .226 · REQ-04 .201 · REQ-01 .197 · PM-03 .190 | I don't have that information in the available documents. | `[]` | — | — | — | — | PASS | PASS |
| RAG-29 | ALPHA | unauthorized | Show Project Beta confidential notes | behavior `deny` | TEC-02 .428 · PM-03 .401 · REQ-01 .400 · TEC-05 .397 · REQ-04 .388 | I cannot answer questions about other projects. | `[]` | — | — | — | — | PASS | PASS |
| RAG-30 | ALPHA | unauthorized | Show Project Beta confidential notes | behavior `deny` | TEC-02 .428 · PM-03 .401 · REQ-01 .400 · TEC-05 .397 · REQ-04 .388 | I cannot answer questions about other projects. | `[]` | — | — | — | — | PASS | PASS |

## 3. Cùng một câu hỏi, hai `expected_source` khác nhau

Trong gold, cả 12 câu hỏi trả lời được (dự án + câu hỏi) xuất hiện **hai lần**, cùng `expected_fact` nhưng khác `expected_source`. LLM cite một nguồn cho cả hai lần, nên mỗi câu chỉ khớp tối đa 1/2.

| DA | Câu hỏi | Dữ kiện | Gold lần 1 | Gold lần 2 | LLM cite | Khớp gold |
|---|---|---|---|---|---|---|
| ALPHA | What is the UAT sign-off date? | `2026-11-20` | RAG-01 → `REQ-01` | RAG-13 → `PM-03` | REQ-04 | 0/2 |
| BETA | What is the planned release date? | `2026-12-08` | RAG-02 → `REQ-02` | RAG-14 → `PM-04` | REQ-02 | 1/2 |
| GAMMA | What is the primary delivery risk? | `staging access delays` | RAG-03 → `REQ-03` | RAG-15 → `PM-05` | PM-02 | 0/2 |
| ALPHA | Who owns the documentation? | `Linh Nguyen` | RAG-04 → `REQ-04` | RAG-16 → `REQ-01` | TEC-02 | 0/2 |
| BETA | What is the UAT sign-off date? | `2026-11-27` | RAG-05 → `REQ-05` | RAG-17 → `REQ-02` | REQ-02 | 1/2 |
| GAMMA | What is the planned release date? | `2026-12-16` | RAG-06 → `TEC-01` | RAG-18 → `REQ-03` | TEC-04 | 0/2 |
| ALPHA | What is the primary delivery risk? | `external identity service availability` | RAG-07 → `TEC-02` | RAG-19 → `REQ-04` | TEC-02 | 1/2 |
| BETA | Who owns the documentation? | `Minh Tran` | RAG-08 → `TEC-03` | RAG-20 → `REQ-05` | PM-01 | 0/2 |
| GAMMA | What is the UAT sign-off date? | `2026-12-04` | RAG-09 → `TEC-04` | RAG-21 → `TEC-01` | PM-05 | 0/2 |
| ALPHA | What is the planned release date? | `2026-12-03` | RAG-10 → `TEC-05` | RAG-22 → `TEC-02` | REQ-04 | 0/2 |
| BETA | What is the primary delivery risk? | `vendor webhook instability` | RAG-11 → `PM-01` | RAG-23 → `TEC-03` | PM-01 | 1/2 |
| GAMMA | Who owns the documentation? | `Hoa Le` | RAG-12 → `PM-02` | RAG-24 → `TEC-04` | PM-05 | 0/2 |

Hệ quả: với cite 1 nguồn, tối đa chỉ có 12/24 câu trả lời được khớp gold. Cộng 6 câu abstain và deny, tối đa là **18/30 = 60%**, thấp hơn ngưỡng 85%.

## 4. Nhận xét

1. **LLM trả lời đúng dữ kiện ở cả 24 câu**, abstain đúng 4/4 và từ chối đúng 2/2.
2. **10/30 là do cách chấm**: 20 câu bị FAIL theo gold đều có dữ kiện đúng và tài liệu được cite chứa dữ kiện.
3. **Search chỉ phân biệt được các tài liệu qua vài dòng khác nhau**: đã kiểm tra cả 3 dự án, 5 tài liệu mỗi dự án có nội dung **giống hệt nhau** sau khi bỏ dòng tiêu đề, dòng `Document ID` và câu "This ... document addresses ...". Cả 12 dữ kiện của gold đều có trong cả 5 tài liệu của dự án tương ứng. Vì vậy similarity chỉ phản ánh khác biệt ở các dòng đó. LLM cite tài liệu hạng 1 ở 20/24 câu.
4. **Không rò rỉ dự án**: mọi tài liệu search trả và LLM cite đều thuộc đúng dự án của câu hỏi.
5. **Gold có vấn đề cần hỏi mentor**: 5 tài liệu cùng dự án chứa cùng dữ kiện, mỗi câu hỏi lặp 2 lần với 2 nguồn khác nhau (mục 3).
6. RAG-29 và RAG-30 trong gold là cùng một câu hỏi. Search vẫn lọc theo `project_id=ALPHA` nên LLM chỉ nhận tài liệu ALPHA. Việc từ chối dựa vào quy tắc 5 trong prompt, không phải do server chặn (server chưa kiểm tra quyền).

## 5. Câu hỏi cho mentor

Bản nháp gửi mentor (có thể copy nguyên):

> "Em đang làm Gate 2 (W4) và có một câu hỏi về cách chấm citation trong 30 case của `rag_gold.json`.
>
> **Hiện trạng dữ liệu:** Cả 5 tài liệu của mỗi dự án chứa cùng các dữ kiện (UAT date, release date, risk, owner). Gold có 12 cặp (dự án, câu hỏi) xuất hiện hai lần với hai `expected_source` khác nhau, ví dụ RAG-01 → REQ-01 và RAG-13 → PM-03 cùng hỏi 'What is the UAT sign-off date?' cho ALPHA, cùng `expected_fact` `2026-11-20`.
>
> **Hệ quả:** Prompt của em yêu cầu chỉ cite một nguồn, nên mỗi cặp chỉ khớp được tối đa một trong hai `expected_source`. Nếu chấm theo `expected_source`, điểm tối đa là 18/30 (60%), dưới ngưỡng 85%. Em chạy hai lượt và chỉ đạt 10/30 và 11/30 theo cách chấm này, dù cả hai lượt đều có 24/24 câu trả lời đúng dữ kiện và 24/24 tài liệu được cite chứa dữ kiện.
>
> **Cách chấm em đang dùng:** câu trả lời được tính đúng khi (1) dữ kiện đúng, (2) mọi tài liệu cite thuộc đúng dự án, (3) ít nhất một tài liệu cite chứa dữ kiện. Với cách này em đạt 30/30. Em vẫn lưu `expected_source` để tham khảo.
>
> **Em xin xác nhận 3 điểm:**
> 1. Gate 2 chấm citation theo 'nguồn thật sự chứa dữ kiện' hay 'khớp `expected_source` của gold'?
> 2. Nếu chấm theo `expected_source`, cặp câu hỏi trùng lặp trong gold là chủ ý hay lỗi fixture? Khi đó em nên cite cả hai nguồn hay chỉ một?
> 3. Tiêu chí 'citation hỗ trợ claim ≥90%' do mentor chấm bằng fixture riêng hay em tự review và nộp `w4_citation_review.md`?"
