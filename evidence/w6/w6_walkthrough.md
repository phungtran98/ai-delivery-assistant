# Demo W6 — Báo cáo tuần và PM duyệt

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

1. Chọn **BETA → Member**, sprint **12**, kỳ **16–20/11/2026** rồi bấm **Generate draft**. Mở một trích dẫn để đối chiếu nhận định với đoạn tài liệu hoặc issue. Dữ liệu mẫu tại ngày chốt có 10 issue, 4 quá hạn và 2 blocker.
2. Kiểm tra nút gửi chưa hiện ở bản `draft`. Ca **W6-09** kiểm tra trực tiếp qua API và nhận **409** với `report_approval_required`.
3. Bấm **Submit for review**. Chuyển sang **BETA → PM**, mở báo cáo trong **Pending review**, đọc nội dung và các nguồn rồi bấm **Approve**.
4. Bấm **Send approved report (simulation)**. Mở **Review history** và kiểm tra các sự kiện `created`, `submitted`, `approved`, `sent` có đúng phiên bản và tài khoản.
5. Mở **Edit report**, thêm tiêu đề phụ `## Ghi chú bản sửa` và lưu. Bản v2 quay về `draft`. Gửi duyệt lại rồi mở **Changes since previous version** với tài khoản PM để đối chiếu.

Chạy `.venv/bin/python scripts/evaluate_w6.py --output-dir /tmp/w6-demo-eval` để kiểm tra lại toàn bộ workflow và các ca lỗi. Kết quả chạy nộp bài được ghi ở [W6_EVAL.md](W6_EVAL.md).
