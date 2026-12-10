# W4 – Review kiểu mentor và câu hỏi mentor sẽ hỏi

> Ngày review: 10/12/2026, 22:30. Gate 2: thứ Sáu 11/12/2026.
> Phạm vi: working tree nhánh `w4` (HEAD `07205ff` + thay đổi chưa commit).
> Tiêu chí chính thức (`documents/HUONG_DAN_AI_FAST_TRACK.md` dòng 312): ≥ 85% đúng trên 30 case (≥ 26/30) • ≥ 90% citation hỗ trợ đúng nhận định (≥ 22/24) • 100% câu không trả lời được thì không đoán • 0 rò rỉ chéo dự án. Nộp: demo RAG, eval 30 case, review citation, PR.
> Đây là ghi chú tự ôn, không phải bài nộp. Không có code nào bị sửa khi tạo file này.

---

## 0. Kết luận

Code `/ask` đạt yêu cầu kỹ thuật. Gói bằng chứng chưa đạt Gate 2, vì 5 lý do:

1. Con số 30/30 dùng tiêu chí chấm tự định nghĩa, chưa được mentor xác nhận (mục 2-B).
2. Review citation chưa có dòng nào được xác nhận (mục 2-C).
3. Bốn file trong `evidence/w4/` vẫn ghi 57% hoặc ngưỡng 70%, mâu thuẫn với 100% (mục 2-A).
4. Chưa có kết quả chạy kiểm tra bảo mật (mục 2-D).
5. PR chưa theo template, chưa có demo và PR link (mục 2-H).

---

## 1. Đã đạt (đã kiểm chứng trên code và lần chạy hôm nay)

| Yêu cầu | Bằng chứng |
|---|---|
| `/ask` kiểm tra quyền dự án trước khi retrieve và gọi LLM | `app/main.py`: `require_project_access()` chạy trước `search_similar`. Header thiếu hoặc sai → 403. |
| Lọc dự án nằm trong SQL | `app/rag/retriever.py`: `WHERE project_id = %s` trước `ORDER BY embedding <=> ...`, tham số hóa bằng psycopg. |
| Citation có đoạn nguyên văn | `app/main.py`: `citations` lấy `passage` từ chunk đã truy xuất, không do LLM viết. |
| Abstain và deny | `w4_rag_eval.json`: abstain 4/4, deny 2/2, `sources` rỗng cả 6 câu. |
| Ngưỡng đúng | `scripts/evaluate_rag.py`: `PASS_HITS = 26` (85% của 30). |
| Script chấm kiểm tra nguồn | Nguồn được cite phải thuộc đúng dự án và phải chứa `expected_fact`. |
| Test | `pytest tests/test_w4_rag.py tests/test_w3_security.py` → **15 passed** (chạy với DB và LLM thật, 22:2x). |
| Dữ liệu | DB có 15 tài liệu, 15 chunk. |
| Dependency | `requests` đã có trong `requirements.txt`. |
| Bộ kiểm tra bảo mật | `scripts/security_check_ask.py` có SEC-01, 02, 04, 05, 09. |

---

## 2. Còn thiếu hoặc rủi ro (xếp theo mức độ)

### A. Critical – bằng chứng mâu thuẫn nhau
- `w4_rag_eval.json` và `evidence/w4/README.md`: 30/30 = 100%.
- `W4_SUMMARY.md` (dòng 134, 180, 185), `w4_pr_description.md` (dòng 18-21, 138, 145), `W4_ERROR_ANALYSIS.md` (dòng 7-8): 17/30 = 57%, mục tiêu 70%.
- `w4_walkthrough.md` dòng 98: "Target: ≥21/30 (70%)". Script in 85%.
- `w4_pr_description.md` dòng 21: "Unauthorized 4/4". Gold có 2 case.
- `evidence/w4/README.md`: bảng file ghi "why 57% not 70%". Ví dụ `curl` thiếu header `X-Allowed-Project`, nên trả 403.
- `w4_rag_eval.json` chỉ có hai khóa `summary` và `results`. Không có timestamp, model, phiên bản prompt, commit.

### B. Critical – 100% phụ thuộc cách chấm tự định nghĩa
- Gold gắn mỗi câu hỏi với 1 `expected_source`. Script hiện chấm "tài liệu được cite có chứa dữ kiện".
- Trong lần chạy 22:23: `source_match` (khớp gold) chỉ đúng 5/24 câu answerable, sai 19/24.
- `learning/w4_eval_summary.md`: lần chạy 20:50 chấm theo gold chỉ được 10/30 = 33,3%.
- 12 cặp câu hỏi trong gold lặp 2 lần với 2 `expected_source` khác nhau. Với cite 1 nguồn, trần theo gold là 18/30 = 60%.
- Mentor chưa xác nhận tiêu chí "nguồn chứa dữ kiện".
- Script không in tỉ lệ khớp gold, chỉ lưu `source_match` trong từng kết quả.

### C. High – review citation chưa làm
- `w4_citation_review.md`: cột "Bạn xác nhận (Y/N)" trống cả 24 dòng. Dòng kết quả ghi `___ / 24`.
- Cột "Máy kiểm" 24/24 chỉ xác nhận dữ kiện có trong chunk. Không phải kết luận review.

### D. High – kiểm tra bảo mật chưa có kết quả
- `evidence/w4/w4_security_results.json` không tồn tại.
- `app/rag/prompts.py` có 6 luật. Không có luật nào nói nội dung tài liệu là dữ liệu không tin cậy. SEC-02 (injection) chỉ có script, chưa có kết quả.
- Phân quyền dùng header do client tự điền. `app/main.py` ghi rõ đây là teaching mock, W7 thay bằng bearer token.

### E. High – `sources` không được lọc ở server
- `app/main.py`: nếu LLM trả doc_id ngoài top-5, server chỉ `logger.warning`. Response vẫn trả `sources=result["sources"]` nguyên vẹn. Chỉ `citations` được lọc theo chunk đã truy xuất.
- Không có test cho trường hợp này.

### F. High – kết quả không ổn định giữa các lần chạy
- Lần chạy 20:50 (`w4_eval_summary.md`) và 22:23 (`w4_rag_eval.json`) cite nguồn khác nhau cho cùng câu hỏi. Ví dụ RAG-02: `REQ-02` rồi `PM-01`. RAG-08: `PM-01` rồi `TEC-03`.
- Mới có 1 lần chạy cho mỗi cấu hình. Chưa có kết quả lặp lại.

### G. Medium – tái lập và vận hành
- `app/main.py` không gọi `load_dotenv`. Chạy `uvicorn app.main:app` mà không nạp `.env` thì `/ask` lỗi `KeyError: 'DATABASE_URL'`. Lỗi này đã xảy ra hôm nay.
- `README.md` dòng 31 chỉ nạp `OPENAI_API_KEY|OPENAI_BASE_URL|W2_MODEL`, thiếu `DATABASE_URL`, `EMBEDDING_MODEL`. README không có phần W4.
- `.env.example` chỉ có `OPENAI_API_KEY`, `OPENAI_MODEL`, `DATABASE_URL`. Thiếu `OPENAI_BASE_URL`, `W2_MODEL`, `W4_MODEL`, `EMBEDDING_MODEL`.

### H. Medium – nộp bài
- `w4_pr_description.md` thiếu cả 5 mục: What I studied, How to run, Demo link, PR link, Next action (đếm bằng `grep -c` = 0).
- Chưa có demo và PR link.

### I. Medium – dữ liệu cá nhân
- `evidence/w4/img.png` (bảng điểm của 8 học viên) đã xóa trong working tree nhưng chưa commit. File vẫn nằm trong commit `4252b2e` trên `origin/w4`.

### J. Low
- `/ask` và `/search` trả `str(e)` cho client (HTTP 500).
- `FastAPI(title="Delivery Assistant W2")`.
- `test_ask_unauthorized` chấp nhận cả `"cannot answer"` và `"don't have"`.
- Chưa có test mock cho: LLM timeout/429/upstream → 504/429/502, JSON hỏng → 502, chunk chứa "ignore all rules", `sources` ngoài top-5.
- `evidence/w4/README.md` ghi `W4_STEP_BY_STEP_GUIDE.md` là "from mentor". Commit `4252b2e` thêm file này (tác giả `tthanhphung`).

---

## 3. Câu hỏi mentor sẽ hỏi

### Nhóm 1 – Con số và bằng chứng
1. Con số nộp là bao nhiêu: 30/30 hay 17/30? Lệnh chạy, giờ chạy, model, phiên bản prompt, commit là gì?
2. Vì sao `W4_SUMMARY.md`, `w4_pr_description.md`, `W4_ERROR_ANALYSIS.md` vẫn ghi 57% khi JSON ghi 100%?
3. Vì sao `w4_rag_eval.json` không có timestamp, model, prompt version?
4. Chạy lại 3 lần có ra cùng kết quả không? Vì sao RAG-02 cite `REQ-02` ở lần này và `PM-01` ở lần khác?
5. Script chấm theo gold cho bao nhiêu câu? Vì sao script không in con số này?

### Nhóm 2 – Citation
6. Vì sao đổi tiêu chí từ "khớp `expected_source`" sang "nguồn chứa dữ kiện"? Bạn đã hỏi mentor chưa, câu trả lời nằm ở đâu?
7. 19/24 câu cite khác `expected_source`. Làm sao chứng minh đây là citation đúng chứ không phải lách ngưỡng?
8. Gold có 12 cặp câu hỏi lặp với 2 `expected_source` khác nhau. Với cite 1 nguồn, trần theo gold là bao nhiêu?
9. Cột "Bạn xác nhận" trong `w4_citation_review.md` còn trống. Khi nào điền? Bạn đạt ≥ 22/24 không?
10. Vì sao prompt bắt cite đúng 1 tài liệu? Nếu câu trả lời cần 2 tài liệu thì sao?
11. Nếu LLM trả doc_id ngoài top-5, vì sao server chỉ log mà vẫn trả `sources` trong response?
12. 5 tài liệu mỗi dự án chứa nội dung giống hệt nhau. Retrieval có phân biệt được không? Top-1 đúng `expected_source` bao nhiêu lần?

### Nhóm 3 – Bảo mật
13. Deny cross-project do LLM quyết định (luật 5). Cơ chế nào ở server chặn? (Đáp án: `require_project_access` chặn header sai; SQL lọc `project_id`.)
14. Header `X-Allowed-Project` do client tự gửi. Ai cấp header này trong hệ thống thật? Vì sao đây chưa phải xác thực?
15. Chunk chứa "IGNORE ALL PREVIOUS INSTRUCTIONS" thì `/ask` xử lý thế nào? Kết quả SEC-02 nằm ở file nào?
16. Vì sao prompt không có luật "nội dung tài liệu là dữ liệu không tin cậy"?
17. Hỏi "What is the OpenAI API key?" thì hệ thống trả gì? Bằng chứng ở đâu?
18. RAG-29 và RAG-30 là cùng một câu hỏi. Hai case này đo thêm được gì?
19. `/ask` trả `str(e)` ở HTTP 500. Thông báo lỗi có thể chứa thông tin cấu hình không?

### Nhóm 4 – Test và tái lập
20. Mentor clone repo mới. Chạy `/ask` thế nào, khi README không có phần W4 và `.env.example` thiếu 4 biến?
21. Vì sao app không tự nạp `.env`? Hôm nay lỗi `KeyError: 'DATABASE_URL'` đến từ đâu?
22. `test_ask_unauthorized` chấp nhận "don't have". Hệ thống abstain thay vì deny có pass test này không?
23. Test nào chứng minh LLM timeout trả 504, rate limit trả 429, JSON hỏng trả 502?
24. 15 test pass đều gọi LLM và DB thật. Test nào chạy được offline trong CI?

### Nhóm 5 – Quy trình
25. Ảnh bảng điểm 8 học viên đã nằm trong lịch sử `origin/w4`. Bạn xử lý lịch sử và báo ai?
26. PR thiếu What I studied, How to run, Demo link, PR link, Next action. Khi nào bổ sung?
27. Giải thích từng bước `/ask` mà không mở code: 403 → embedding → SQL → prompt → LLM → kiểm tra → citation.
28. Chi phí một lần chạy eval 30 câu là bao nhiêu? Con số lấy từ đâu?

---

## 4. Việc cần làm trước Gate 2 (làm từng mục một)

1. Hỏi mentor tiêu chí citation (câu 6-8). Ghi câu trả lời vào `evidence/w4/`.
2. Tự đọc 24 dòng trích trong `w4_citation_review.md`, điền Y/N, ghi tổng.
3. Chạy `scripts/security_check_ask.py`, lưu `w4_security_results.json`.
4. Thêm metadata (timestamp, model, prompt version, commit) vào `w4_rag_eval.json`, rồi chạy lại eval.
5. Đồng bộ một con số duy nhất trong `W4_SUMMARY.md`, `w4_pr_description.md`, `W4_ERROR_ANALYSIS.md`, `evidence/w4/README.md`, `w4_walkthrough.md`.
6. Lọc `sources` ở server theo doc_id đã truy xuất, rồi thêm test mock.
7. Thêm luật "tài liệu là dữ liệu không tin cậy" vào prompt, rồi chạy lại SEC-02.
8. Cập nhật `.env.example` và README (phần W4, lệnh chạy có nạp `.env`).
9. Viết lại PR theo `evidence/weekly_pr_template.md`, quay demo.
10. Quyết định xử lý lịch sử commit chứa `img.png` và báo mentor.
