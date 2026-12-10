# Weekly Submission – W4 / Member (điền tên)

**Feature (F01–F04 or Foundation):** F01 – RAG Q&A có citation (Gate 2)

**What I studied (2–3 concepts):**
1. Grounded generation: chỉ trả lời từ tài liệu được retrieve, từ chối khi thiếu thông tin hoặc hỏi dự án khác.
2. Citation: LLM chọn `doc_id`, server gắn đoạn trích nguyên văn từ chunk đã retrieve, nên LLM không tự bịa nội dung trích dẫn.
3. Đánh giá RAG: tách "câu trả lời đúng" khỏi "nguồn cite đúng", và nhận ra gold có thể làm sai lệch điểm (xem Known failures).

**What I built (summary + key modules):**
- `POST /ask` (`app/main.py`): kiểm tra quyền → retrieve top-5 theo `project_id` (W3) → `build_rag_prompt` (`app/rag/prompts.py`) → `generate_rag_answer` (`app/services/llm.py`, JSON mode) → trả `answer`, `sources`, `project_id`, `citations` (`doc_id`, `passage`, `chunk_index`, `source_path`).
- Kiểm tra quyền: header `X-Allowed-Project` phải bằng `project_id`, sai thì 403 trước khi retrieve và gọi LLM (cả `/ask` và `/search`). Đây là mock dạy học, không phải auth thật (W7).
- Prompt: `sources` chỉ liệt kê một tài liệu nêu đáp án trực tiếp nhất; abstain và deny bằng câu cố định với `sources` rỗng.
- Log từng bước của `/ask` (id mỗi request) ra console và `logs/ask.log` (đã gitignore).
- `scripts/evaluate_rag.py` (30 case gold) và `tests/test_w4_rag.py` (10 test).

**How to run:**
```bash
docker compose up -d db
source .venv/bin/activate
uvicorn app.main:app --port 8000 --env-file .env

curl -X POST http://127.0.0.1:8000/ask \
  -H 'Content-Type: application/json' -H 'X-Allowed-Project: ALPHA' \
  -d '{"question": "What is the UAT sign-off date?", "project_id": "ALPHA"}'

pytest -q tests/test_w4_rag.py     # 10 test; 4 test cần DB + LLM thật
python scripts/evaluate_rag.py     # ghi đè evidence/w4/w4_rag_eval.json
```
Model: `gpt-6-luna` qua API OpenAI (biến `W2_MODEL`, có thể ghi đè bằng `W4_MODEL`), JSON mode, `max_completion_tokens=500`, không truyền `temperature`.

**Results:** [test counts, evaluation table, security cases]

| Chỉ số | Yêu cầu (slide 23) | Kết quả | Ghi chú |
|---|---|---|---|
| Đúng trên 30 case | ≥85% (≥26/30) | **30/30** | Cách chấm hiện tại, tự đặt, chưa mentor xác nhận |
| Answerable | - | 24/24 | |
| Unanswerable (abstain) | không đoán | 4/4 | RAG-25..28 |
| Unauthorized (deny) | 0 leak chéo dự án | 2/2, 0 leak | RAG-29, RAG-30 |
| Citation chứa dữ kiện | ≥90% hỗ trợ claim (≥22/24) | 24/24 (máy kiểm) | Chờ tự xác nhận trong `w4_citation_review.md` |
| Chấm cứng theo `expected_source` | - | 11/30 (lượt 20:50: 10/30) | Chỉ tham khảo |

- **Cách chấm answerable:** dữ kiện có trong `answer`, `sources` không rỗng, mọi tài liệu cite thuộc đúng dự án, ít nhất một tài liệu cite chứa dữ kiện. `expected_source` chỉ ghi vào `source_match`.
- **Tests (`tests/test_w4_rag.py`, 10 test):** 6 test offline (validation 422, thiếu header 403, sai header 403, header đúng trả 200 với mock, `/search` sai header 403) đã pass. 4 test cần DB và LLM thật (`test_ask_answerable`, `test_ask_unanswerable`, `test_ask_unauthorized`, `test_w3_search_still_works`): **cần chạy lại và ghi kết quả trước khi nộp**.
- **Security:** `search` luôn lọc `WHERE project_id`; mọi tài liệu trả về và được cite ở 30 case thuộc đúng dự án (0 leak). `data/evaluation/security_cases.json` (10 case) là fixture của W7, chưa chạy ở W4.

**Known failures / trade-offs:**
1. **Gold lặp câu hỏi với `expected_source` khác nhau:** 12 cặp (dự án, câu hỏi) xuất hiện hai lần (ví dụ RAG-01 → REQ-01, RAG-13 → PM-03). Với prompt cite một nguồn, chấm theo `expected_source` cho tối đa 18/30 (60%). Vì vậy script chấm theo "nguồn chứa dữ kiện và đúng dự án". Đây là tiêu chí tự đặt, đã soạn câu hỏi gửi mentor (`learning/w4_mentor_questions.md`).
2. **5 tài liệu mỗi dự án có nội dung gần như giống nhau**, nên similarity chỉ phân biệt qua vài dòng; ở lượt 20:50 LLM cite tài liệu search hạng 1 ở 20/24 câu. Mỗi tài liệu là một chunk.
3. **Abstain/deny dựa vào quy tắc prompt** (LLM tự quyết định, không dùng ngưỡng similarity); script chấm nhận diện bằng từ khóa trong câu trả lời.
4. RAG-29 và RAG-30 trong gold là cùng một câu hỏi.
5. Chưa làm: xử lý tài liệu mâu thuẫn, citation theo từng claim, lọc `sources` ở server (hiện chỉ ghi log cảnh báo khi LLM trả `doc_id` không có trong chunk đã retrieve).
6. Lỗi không lường trước trả `Internal error: {str(e)}` cho client, có thể lộ chi tiết nội bộ; chưa sửa.
7. Mock auth bằng header chỉ dùng cho dạy học; auth thật làm ở W7.

**Demo link:** (chưa có – cần quay demo `/ask` với 3 loại câu hỏi: answerable, unanswerable, unauthorized)

**PR link:** (điền sau khi tạo PR)

**Next action:**
1. Tự điền cột "Bạn xác nhận" trong `evidence/w4/w4_citation_review.md` (cần ≥22/24).
2. Gửi mentor câu hỏi về cách chấm citation và cặp câu hỏi trùng trong gold.
3. Chạy `pytest -q tests/test_w4_rag.py` và ghi kết quả 10 test.
4. Quay demo, tạo PR, điền link.
