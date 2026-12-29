# Demo W6 — Báo cáo tuần và PM duyệt

**Trang HTML mentor** (target, eval, schema, workflow, scenario): [w6_mentor_demo_page.html](w6_mentor_demo_page.html).

## Khởi động

Chạy từ thư mục repo với Python trong môi trường ảo đã cài `requirements.txt`. Cấu hình PostgreSQL và model trong `.env`.

```bash
docker compose up -d db
.venv/bin/python -m app.report_auth
.venv/bin/python app/rag/init_db.py
.venv/bin/python app/rag/ingest.py
```

Chạy ba dịch vụ sau ở ba terminal riêng.

```bash
.venv/bin/uvicorn app.mock_jira:app --port 8001
.venv/bin/uvicorn app.main:app --env-file .env --port 8000
.venv/bin/streamlit run app/ui/streamlit_app.py
```

## Trình diễn trên tab Weekly report

1. Chọn **BETA → Member**, sprint **12**, kỳ **16–20/11/2026** rồi bấm **Generate draft**. Bấm **Review** và mở trích dẫn `BETA-103` để xem snapshot của issue. Dữ liệu mẫu tại ngày chốt có 10 issue, 2 đang Done, 4 quá hạn và 2 blocker. Jira mock thiếu ngày chuyển sang Done để xác định việc hoàn tất trong kỳ.
2. Kiểm tra nút gửi chưa hiện ở bản `draft`. Ca **W6-09** thử gửi bằng tài khoản PM qua API và nhận **409** với `report_approval_required`.
3. Bấm **Submit for review → Confirm submission**. Chuyển sang **BETA → PM**, mở báo cáo trong **Pending review** để đọc nháp và nguồn. Bấm **Approve / Reject** rồi chọn **Confirm approval** trong hộp thoại.
4. Giữ vai **PM** và bấm **Send approved report (simulation)**. Mở **Review history** và kiểm tra các sự kiện `created`, `submitted`, `approved`, `sent` có đúng phiên bản và tài khoản. Chuyển sang **Member** để kiểm tra chỉ còn thông tin trạng thái gửi.
5. Bấm **Edit**, thêm tiêu đề phụ `## Ghi chú bản sửa` và bấm **Save revision**. Bấm **Review** để kiểm tra v2 quay về `draft` và cần duyệt lại. Nếu muốn trình bày phần đối chiếu bản sửa, mở **Changes since previous version** với tài khoản PM.

Chạy `.venv/bin/python scripts/evaluate_w6.py --output-dir /tmp/w6-demo-eval` để kiểm tra lại toàn bộ workflow và các ca lỗi. Kết quả chạy nộp bài được ghi ở [W6_EVAL.md](W6_EVAL.md).
