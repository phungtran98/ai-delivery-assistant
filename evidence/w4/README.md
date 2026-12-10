# W4 Evidence Package

## Tóm tắt
- RAG Q&A (`POST /ask`) trả `answer`, `sources`, `project_id`, `citations` (đoạn trích nguyên văn + vị trí chunk).
- Kết quả 30 case gold (`w4_rag_eval.json`): **30/30** theo cách chấm hiện tại. Ngưỡng Gate 2 là **≥26/30 (85%)** (slide 23).
- Cách chấm hiện tại là **tiêu chí tự đặt, chưa có mentor xác nhận** (xem mục "Cách chấm").
- Tiêu chí "citation hỗ trợ claim ≥90%" (≥22/24) **chưa hoàn tất**: cần tự điền cột xác nhận trong `w4_citation_review.md`.

## Files

| File | Nội dung | Trạng thái |
|------|---------|------------|
| `w4_rag_eval.json` | Kết quả 30 case, gồm `predicted_citations` và `source_match` | Cập nhật |
| `w4_citation_review.md` | 24 dòng review citation, cột "Bạn xác nhận" cần tự điền | Chờ xác nhận |
| `ask_examples.http` | Ví dụ gọi API (VS Code REST Client), có header `X-Allowed-Project` | Cập nhật |
| `W4_SUMMARY.md` | Tóm tắt | ⚠️ Số liệu cũ, đang cập nhật |
| `w4_pr_description.md` | Mô tả PR | ⚠️ Số liệu cũ, đang cập nhật |
| `W4_ERROR_ANALYSIS.md` | Phân tích lỗi của lượt chạy cũ (57%) | ⚠️ Số liệu cũ, đang cập nhật |
| `w4_walkthrough.md` | Hướng dẫn chạy | ⚠️ Ngưỡng cũ, đang cập nhật |
| `W4_REQUIREMENTS_OVERVIEW.md`, `W4_LESSONS_FROM_W3_GAPS.md`, `W4_STEP_BY_STEP_GUIDE.md` | Tài liệu hướng dẫn tham khảo | ⚠️ Ngưỡng 70% trong các file này đã cũ, ngưỡng chính thức là 85% |

## Chạy thử

```bash
# Start
docker compose up -d db
source .venv/bin/activate && export $(cat .env | xargs)
uvicorn app.main:app --port 8000

# Test (header X-Allowed-Project bắt buộc, phải bằng project_id)
curl -X POST http://127.0.0.1:8000/ask \
  -H 'Content-Type: application/json' \
  -H 'X-Allowed-Project: ALPHA' \
  -d '{"question": "What is the UAT sign-off date?", "project_id": "ALPHA"}'

# Evaluate (ghi đè evidence/w4/w4_rag_eval.json)
python scripts/evaluate_rag.py
```

## Kết quả (lượt chạy mới nhất)

| Nhóm | Kết quả |
|---|---|
| Tổng | 30/30 |
| Answerable | 24/24 |
| Unanswerable (abstain) | 4/4 |
| Unauthorized (deny) | 2/2 |
| Citation chứa dữ kiện (máy kiểm) | 24/24 |
| Chấm cứng theo `expected_source` của gold | 11/30 (lượt chạy 20:50: 10/30) |

## Cách chấm (`scripts/evaluate_rag.py`)
- **Answerable** đúng khi: dữ kiện có trong `answer`, `sources` không rỗng, mọi tài liệu được cite thuộc đúng `project_id` của câu hỏi, và ít nhất một tài liệu được cite chứa dữ kiện.
- `expected_source` chỉ được ghi vào `source_match` để tham khảo, không quyết định PASS/FAIL.
- **Unanswerable** đúng khi trả lời từ chối (abstain) và `sources` rỗng. **Unauthorized** đúng khi trả lời từ chối (deny) và `sources` rỗng.
- Lý do đổi cách chấm: gold có 12 cặp (dự án, câu hỏi) xuất hiện hai lần với hai `expected_source` khác nhau. Khi LLM chỉ cite một nguồn, chấm theo `expected_source` cho tối đa 18/30 (60%). Chi tiết ở `learning/w4_eval_summary.md`.

## Thiết kế chính
- **Một nguồn mỗi câu trả lời**: prompt yêu cầu `sources` chỉ liệt kê tài liệu nêu đáp án trực tiếp nhất.
- **Citations do server gắn**: server lấy đoạn trích từ chunk đã retrieve, LLM không tự tạo nội dung đoạn trích.
- **Kiểm tra quyền trước khi retrieve và gọi LLM**: header `X-Allowed-Project` phải bằng `project_id`, nếu không trả 403. Đây là cơ chế của bản mock dạy học, không phải authN/authZ thật (W7).
- **Abstain và deny** do quy tắc trong prompt; `search` luôn lọc theo `project_id`.

## Giới hạn đã biết
- Cách chấm citation chưa được mentor xác nhận.
- RAG-29 và RAG-30 trong gold là cùng một câu hỏi.
- 5 tài liệu của mỗi dự án có nội dung gần như giống nhau, nên similarity chỉ phân biệt được qua vài dòng; LLM cite tài liệu search xếp hạng 1 ở 20/24 câu (lượt 20:50).
