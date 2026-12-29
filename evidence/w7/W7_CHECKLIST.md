# W7 — Auth, validation/retry và telemetry

Phạm vi gồm F01 Knowledge Q&A, F02 Sprint Analysis, F03 Weekly Report và F04 PM Review. Nguồn yêu cầu là slide v12, trang in 34–35.

## 1. Xác thực và phân quyền

- [x] Dùng chung Bearer auth cho RAG, Sprint Analysis và Reports. Backend xác định tài khoản, role và phạm vi dự án từ cấu hình runtime.
- [x] Streamlit staging dùng token của phiên đăng nhập. Mock Jira yêu cầu credential dịch vụ ở staging. Documents editor chỉ dùng local.
- [x] Giới hạn report lookup, history và pipeline log theo phạm vi admin được cấp. Kiểm tra vai trò PM và phiên bản đã duyệt khi gửi mô phỏng.
- [x] Kiểm tra thiếu/sai token, truy cập chéo dự án và quyền member/PM ở API.

## 2. Kiểm tra đầu vào và retry

- [x] Validate project, sprint ID và issue key trước khi gọi Jira. Từ chối scope ngoài quyền trước khi truy xuất.
- [x] Timeout Jira 5 giây và tối đa hai lần thử cho mỗi lượt đọc gặp lỗi tạm thời. Báo cáo partial ghi rõ nguồn thiếu và bị chặn gửi.
- [x] RAG phân tách nội dung tài liệu khỏi chỉ dẫn và abstain khi thiếu citation hợp lệ.
- [x] Kiểm tra số lần gọi upstream, trường hợp input sai và trường hợp trả lời thiếu nguồn.

## 3. Telemetry

- [x] Liên kết request ID, report run ID và tool trace. Ghi latency, trạng thái, số lần thử, model, token và chi phí ước tính.
- [x] Loại credential và payload thô khỏi log, trace và API pipeline log.
- [x] Kiểm tra cả luồng thành công và luồng lỗi. Kiểm tra phép tính chi phí với giá mẫu được cấp qua biến môi trường.

## Kết quả xác minh

| Kiểm tra | Kết quả |
|---|---|
| `python -m pytest -q --ignore=tests/test_review_runner.py` | 98 pass, gồm 10 test W7 và luồng đăng nhập Streamlit |
| `python scripts/smoke_test.py` | PASS, đủ fixture và gold case |
| `python scripts/evaluate_w6.py --output-dir <thư-mục-tạm>` | 10/10 workflow, 3/3 ca lỗi với schema PostgreSQL tạm. Ca gửi mô phỏng dùng báo cáo được workflow tạo để giữ dấu xác minh nguồn. |
| F01 qua FastAPI ở chế độ staging trong test | HTTP 200, 5 citation từ pgvector và model đã cấu hình. Yêu cầu sang dự án khác trả 403. |
| F02 qua FastAPI ở chế độ staging trong test | HTTP 200, Jira mock nhận lượt đọc sprint có quyền và trace ghi token usage. |

Chạy `pytest` toàn bộ vẫn vướng lỗi có từ trước khi sửa W7. `tests/test_review_runner.py` import `app.ai_workflow` nhưng module đó không có trên nhánh hiện tại.

Thiết lập token, credential Mock Jira và đơn giá model theo [README](../../README.md#w7-authenticated-mvp). Chi phí RAG và report được để trống nếu chưa cấp đơn giá runtime. Docker/CI/CD, triển khai staging thật và báo cáo đối chiếu đủ 10 security case thuộc đợt tiếp theo.
