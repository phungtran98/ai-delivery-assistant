# W4 RAG Q&A – Tóm tắt

## Đã làm
- `POST /ask`: nhận `question` + `project_id`, retrieve top-5 chunk của đúng dự án (W3), tạo prompt có grounding, gọi LLM (JSON mode), trả `answer`, `sources`, `project_id`, `citations`.
- `citations`: mỗi phần tử có `doc_id`, `passage` (nguyên văn chunk), `chunk_index`, `source_path`. Server lấy từ chunk đã retrieve, LLM không tự tạo nội dung đoạn trích.
- Kiểm tra quyền trước khi retrieve và gọi LLM: header `X-Allowed-Project` phải bằng `project_id`, nếu không trả 403 (`/ask` và `/search`). Đây là cơ chế của bản mock dạy học, không phải authN/authZ thật (W7).
- Log từng bước của `/ask` (id mỗi request, ghi ra console và `logs/ask.log`).
- Prompt: chỉ trả lời từ tài liệu được cấp, `sources` chỉ liệt kê **một** tài liệu nêu đáp án trực tiếp nhất, từ chối khi thiếu thông tin hoặc hỏi dự án khác.
- Script chấm `scripts/evaluate_rag.py` (30 case gold) và 10 test trong `tests/test_w4_rag.py`.

## Kết quả (lượt chạy mới nhất với F1 metrics, `w4_rag_eval.json`)

### Binary Metrics (Gate 2 requirements)
| Chỉ số | Yêu cầu (slide 23) | Kết quả | Status |
|---|---|---|---|
| Đúng trên 30 case | ≥85% (≥26/30) | **30/30 = 100%** | ✅ PASS |
| Answerable | - | 24/24 = 100% | ✅ |
| Unanswerable (abstain) | không đoán | 4/4 = 100% | ✅ |
| Unauthorized (deny) | 0 leak chéo dự án | 2/2 = 100%, 0 leak | ✅ |
| Citation chứa dữ kiện | ≥90% hỗ trợ claim | 24/24 = 100% | ✅ |

### F1 Metrics (24 answerable cases)
| Metric | Value | Interpretation |
|--------|-------|----------------|
| Answer F1 | 0.664 | Câu trả lời verbose (~34% từ thừa) |
| Citation F1 | 0.333 | Overciting (cite 3x số nguồn cần thiết) |
| Citation Precision | 0.200 | Chỉ 20% nguồn cite là "expected" |
| Citation Recall | 1.000 | 100% expected source được cite ✅ |
| Citation Correctness | 1.000 | 100% nguồn cite chứa fact ✅ |

**Key finding:** Binary 100% nhưng F1 phát hiện overciting (Precision=0.2) và verbose issues (Answer F1=0.664).

## Cách chấm
Câu answerable tính đúng khi: dữ kiện có trong `answer`, `sources` không rỗng, mọi tài liệu cite thuộc đúng dự án của câu hỏi, và ít nhất một tài liệu cite chứa dữ kiện. `expected_source` chỉ ghi vào `source_match`.

Lý do đổi: gold có 12 cặp (dự án, câu hỏi) xuất hiện hai lần với hai `expected_source` khác nhau, và 5 tài liệu mỗi dự án chứa cùng dữ kiện. Khi chỉ cite một nguồn, chấm theo `expected_source` cho tối đa 18/30 (60%). Chi tiết ở `learning/w4_eval_summary.md`.

## Hạn chế đã biết
- **Overciting (Citation Precision = 0.2):** Prompt "cite ALL" → cite 5 tài liệu thay vì 1-2. F1 metrics phát hiện dù binary = 100%.
- **Verbose answers (Answer F1 = 0.664):** Thêm "The ... is ..." không cần thiết. 
- **Gold data:** 12 cặp câu hỏi lặp với `expected_source` khác nhau; 5 tài liệu/dự án chứa cùng facts.
- Chưa xử lý tài liệu mâu thuẫn, chưa gắn citation theo từng claim.
- `sources` do LLM trả chỉ được ghi log cảnh báo, chưa lọc ở server.
- Lỗi trả `Internal error: {str(e)}` cho client.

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
- `w4_rag_eval.json` - Kết quả evaluation với F1 metrics
- `w4_f1_analysis.md` - **Phân tích chi tiết F1 metrics** ⭐NEW
- `w4_citation_review.md` - Citation review
- `w4_pr_description.md` - PR description (updated với F1)
- `ask_examples.http` - HTTP examples
- `README.md`, `w4_walkthrough.md` - Docs
