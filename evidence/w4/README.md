# W4 Evidence Package

## Tóm tắt
- RAG Q&A (`POST /ask`) trả `answer`, `sources`, `project_id`, `citations` (đoạn trích nguyên văn + vị trí chunk).
- **Binary accuracy: 30/30 = 100%** ✅ PASS Gate 2 (≥26/30 = 85%)
- **F1 Metrics mới:** Answer F1 = 0.664, Citation F1 = 0.333, Citation Correctness = 1.000
  - Phát hiện: overciting (cite 5 khi cần 1) và verbose answers (thêm từ không cần)
  - Chi tiết: `w4_f1_analysis.md`

## Files

| File | Nội dung | Trạng thái |
|------|---------|------------|
| `w4_rag_eval.json` | Kết quả 30 case với F1 metrics | ✅ Cập nhật |
| `w4_f1_analysis.md` | **Phân tích chi tiết F1 metrics** | ✅ NEW |
| `W4_SUMMARY.md` | Tóm tắt kết quả | ✅ Cập nhật với F1 |
| `w4_pr_description.md` | Mô tả PR | ✅ Cập nhật với F1 |
| `w4_citation_review.md` | 24 dòng review citation | ⚠️ Chờ xác nhận |
| `ask_examples.http` | Ví dụ gọi API | ✅ |
| `README.md` | File này | ✅ Cập nhật |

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

## Kết quả (lượt chạy mới nhất với F1 metrics)

### Binary Metrics
| Nhóm | Kết quả | Status |
|---|---|---|
| **Tổng** | **30/30 = 100%** | ✅ PASS (≥85%) |
| Answerable | 24/24 = 100% | ✅ |
| Unanswerable (abstain) | 4/4 = 100% | ✅ |
| Unauthorized (deny) | 2/2 = 100% | ✅ |
| Citation chứa dữ kiện | 24/24 = 100% | ✅ |

### F1 Metrics (24 answerable)
| Metric | Value | Interpretation |
|--------|-------|----------------|
| Answer F1 | 0.664 | Verbose (thêm ~34% từ thừa) |
| Citation F1 | 0.333 | Overciting (3x số nguồn cần thiết) |
| Citation Precision | 0.200 | Chỉ 20% nguồn cite là "expected" |
| Citation Recall | 1.000 | 100% expected được cite ✅ |
| Citation Correctness | 1.000 | 100% nguồn chứa fact ✅ |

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
- **Overciting (Citation Precision = 0.2):** Prompt "cite ALL" → model cite 5 tài liệu thay vì 1-2. F1 metrics phát hiện issue này.
- **Verbose answers (Answer F1 = 0.664):** Thêm "The ... is ..." không cần thiết.
- **Gold data:** 12 cặp câu hỏi lặp với `expected_source` khác nhau; 5 tài liệu/dự án chứa cùng facts.
- RAG-29 và RAG-30 là cùng câu hỏi.
- Chi tiết phân tích: `w4_f1_analysis.md`
