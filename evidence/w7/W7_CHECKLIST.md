# W7 — Kiểm tra triển khai và bảo mật

Phạm vi gồm F01 Knowledge Q&A, F02 Sprint Analysis, F03 Weekly Report và F04 PM Review. Tiêu chí nghiệm thu lấy từ [slide v12, trang in 34–35](../../documents/TMA_AI_Engineering_Fast_Track_Member_Package_v12_Self_Learning_Ready.pptx).

| Yêu cầu | Triển khai và bằng chứng |
| --- | --- |
| Dockerize và deploy staging qua CI/CD | React/Vite phục vụ từ S3 qua CloudFront. FastAPI chạy trên ECS Fargate, PostgreSQL/pgvector chạy trên RDS, Jira mock chạy trên Lambda. [Staging](https://ai-delivery-asistant.tigerz2h.click/) · [Runbook](W7_DEPLOY_STEP_BY_STEP.md) · [Pipeline 52718225628](https://github.com/phungtran98/ai-delivery-assistant/actions/runs/52718225628) |
| Xác thực và phạm vi dự án | Tài khoản và hash của token được lưu trong PostgreSQL. API kiểm tra token và project. Jira mock kiểm tra service token và chỉ đọc fixture. API yêu cầu PM và phiên bản hợp lệ để gửi mô phỏng. |
| Kiểm tra đầu vào và retry | API kiểm tra project, sprint và tham số công cụ trước khi gọi Jira. Jira client chờ tối đa 5 giây mỗi lượt, tối đa hai lần thử với lỗi tạm. Bản nháp thiếu nguồn bị chặn gửi mô phỏng. |
| Theo dõi latency, token, chi phí và tool trace | Dùng `X-Request-ID` để nối request với `report_run_id` và bước Jira. Chi phí model phụ thuộc đơn giá được cấu hình. Xem [bằng chứng staging](W7_STAGING_EVIDENCE.md) để biết các trường đã ghi nhận. |
| Functional regression và safety cases | Artefact `w7-security-results` của bản c2b625d ghi **10/10 ca đạt**. Suite offline chạy lại trên cùng checkout ghi **105 pass**, bao gồm 10 ca security. Fixture smoke test trả **PASS**. [Workflow](../../.github/workflows/w7.yml) · [Bộ ca W7](../../tests/test_w7_security_matrix.py) |
| Kiểm tra log với dữ liệu nhạy cảm | Test kiểm tra token, câu hỏi và payload mẫu không xuất hiện trong telemetry của ca kiểm thử. Kết quả áp dụng cho phạm vi test đã chạy. [Test telemetry và khử dữ liệu nhạy cảm](../../tests/test_w7_hardening.py) |

## Phạm vi kiểm thử

Kết quả chạy local dùng cùng phạm vi với CI offline, gộp thêm bộ SEC-01–10 mà CI chạy ở job step riêng.

```bash
python scripts/smoke_test.py
python -m pytest -q -m 'not live_model' --ignore=tests/test_review_runner.py --ignore=tests/test_w3_security.py
```

Bốn test đánh dấu `live_model` được loại khỏi lượt chạy offline. `test_w3_security.py` dùng trực tiếp DB và embedding đã cấu hình. `test_review_runner.py` phụ thuộc module `app.ai_workflow` hiện không có trên nhánh W7.

## Các điểm cần chốt trước khi mở rộng staging

- Token cấp từ DB chưa có thời hạn. Đăng xuất xóa phiên trên giao diện. Cần xác định thời hạn và quy tắc thu hồi token ở backend. [Schema phiên](../../app/auth.sql) · [Giao diện đăng xuất](../../web/src/auth/AuthContext.tsx)
- Giao diện hiển thị Generate cho Member. API Generate kiểm tra token và project. Cần xác định quyền tạo báo cáo của PM ở API. [Giao diện báo cáo](../../web/src/pages/ReportsPage.tsx) · [Generate API](../../app/main.py#L326)
