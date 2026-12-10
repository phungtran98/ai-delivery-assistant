# W4 RAG Q&A – Tóm tắt

## Đã làm
- `POST /ask`: nhận `question` + `project_id`, retrieve top-5 chunk của đúng dự án (W3), tạo prompt có grounding, gọi LLM (JSON mode), trả `answer`, `sources`, `project_id`, `citations`.
- `citations`: mỗi phần tử có `doc_id`, `passage` (nguyên văn chunk), `chunk_index`, `source_path`. Server lấy từ chunk đã retrieve, LLM không tự tạo nội dung đoạn trích.
- Kiểm tra quyền trước khi retrieve và gọi LLM: header `X-Allowed-Project` phải bằng `project_id`, nếu không trả 403 (`/ask` và `/search`). Đây là cơ chế của bản mock dạy học, không phải authN/authZ thật (W7).
- Log từng bước của `/ask` (id mỗi request, ghi ra console và `logs/ask.log`).
- Prompt: chỉ trả lời từ tài liệu được cấp, `sources` chỉ liệt kê **một** tài liệu nêu đáp án trực tiếp nhất, từ chối khi thiếu thông tin hoặc hỏi dự án khác.
- Script chấm `scripts/evaluate_rag.py` (30 case gold) và 10 test trong `tests/test_w4_rag.py`.

## Kết quả (lượt chạy mới nhất, `w4_rag_eval.json`)

| Chỉ số | Yêu cầu (slide 23) | Kết quả | Ghi chú |
|---|---|---|---|
| Đúng trên 30 case | ≥85% (≥26/30) | **30/30** | Theo cách chấm hiện tại (tự đặt, chưa mentor xác nhận) |
| Answerable | - | 24/24 | |
| Unanswerable (abstain) | không đoán | 4/4 | |
| Unauthorized (deny) | 0 leak chéo dự án | 2/2, 0 leak | RAG-29, RAG-30 |
| Citation chứa dữ kiện | ≥90% hỗ trợ claim | 24/24 (máy kiểm) | Chờ bạn xác nhận trong `w4_citation_review.md` |
| Chấm cứng theo `expected_source` | - | 11/30 | Lượt 20:50: 10/30. Tối đa lý thuyết 18/30 |

## Cách chấm
Câu answerable tính đúng khi: dữ kiện có trong `answer`, `sources` không rỗng, mọi tài liệu cite thuộc đúng dự án của câu hỏi, và ít nhất một tài liệu cite chứa dữ kiện. `expected_source` chỉ ghi vào `source_match`.

Lý do đổi: gold có 12 cặp (dự án, câu hỏi) xuất hiện hai lần với hai `expected_source` khác nhau, và 5 tài liệu mỗi dự án chứa cùng dữ kiện. Khi chỉ cite một nguồn, chấm theo `expected_source` cho tối đa 18/30 (60%). Chi tiết ở `learning/w4_eval_summary.md`.

## Hạn chế đã biết
- Cách chấm citation chưa được mentor xác nhận (câu hỏi gửi mentor: `learning/w4_mentor_questions.md`).
- Chưa xử lý tài liệu mâu thuẫn nhau, chưa gắn citation theo từng claim.
- `sources` do LLM trả chỉ được ghi log cảnh báo khi không nằm trong chunk đã retrieve, chưa được lọc ở server (citation thì chỉ gồm doc nằm trong chunk đã retrieve).
- Lỗi không lường trước trả `Internal error: {str(e)}` cho client, có thể lộ chi tiết nội bộ.
- Similarity chỉ phân biệt các tài liệu cùng dự án qua vài dòng khác nhau; ở lượt 20:50 LLM cite tài liệu search hạng 1 ở 20/24 câu.

## Cách chạy
```bash
docker compose up -d db
source .venv/bin/activate
uvicorn app.main:app --port 8000 --env-file .env

curl -X POST http://127.0.0.1:8000/ask \
  -H 'Content-Type: application/json' -H 'X-Allowed-Project: ALPHA' \
  -d '{"question": "What is the UAT sign-off date?", "project_id": "ALPHA"}'

pytest -q tests/test_w4_rag.py        # 10 test; 4 test cần DB + LLM thật
python scripts/evaluate_rag.py        # ghi đè evidence/w4/w4_rag_eval.json
```

## File liên quan
`w4_rag_eval.json`, `w4_citation_review.md`, `ask_examples.http`, `w4_pr_description.md`, `W4_ERROR_ANALYSIS.md` (phân tích lượt chạy cũ), `w4_walkthrough.md`.
