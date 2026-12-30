# Weekly Submission – W7 #tthanhphung

**Feature** · F01–F04 — Đóng gói, bảo mật, theo dõi và triển khai AI Delivery Assistant lên staging.

**What I studied**

- Docker ARM64, GitHub Actions và OIDC để triển khai lên AWS.
- Xác thực bằng Bearer token, phân quyền theo dự án và kiểm tra quyền PM ở backend.
- Theo dõi request trong CloudWatch và khôi phục bản phát hành bằng artifact đã lưu.

**What I built**

- Giao diện React/Vite trên S3 và CloudFront. FastAPI chạy trên ECS Fargate, PostgreSQL/pgvector trên RDS, Jira mock chỉ đọc trên Lambda. Mã chính ở `web/src/`, `app/` và `infra/staging/`.
- Đăng nhập và giới hạn dữ liệu theo dự án. Member tạo nháp và gửi duyệt. PM duyệt, từ chối hoặc gửi mô phỏng với kiểm tra quyền và phiên bản ở API.
- Pipeline Terraform validate, regression, security tests và smoke test. Tag `w7-v*` phát hành bản đã build. Workflow rollback nhận `release_tag` để dùng lại image ECS, ZIP Lambda và frontend. Cấu hình ở `.github/workflows/` và `deploy/release-fargate.sh`.
- Log CloudWatch nối `X-Request-ID` với `generation_run_id`, thời gian xử lý, token và lượt đọc Jira.

**How to run** · Mở [staging](https://ai-delivery-asistant.tigerz2h.click/) và dùng tài khoản demo được cấp riêng. Trong **Weekly reports**, tạo nháp ALPHA Sprint 12 và gửi duyệt bằng Member. Đăng nhập bằng PM để duyệt và chọn **Simulate send**. Xem hướng dẫn triển khai trong `evidence/w7/W7_DEPLOY_STEP_BY_STEP.md`.

**Results** · Tag **w7-v1** (commit **80acfb7**) deploy thành công ở lượt 2. ECS, Lambda và frontend đã được đối chiếu với artifact đã lưu. **10/10 ca SEC-01–10 đạt** trong CI, **105 ca offline đạt** khi chạy local. Demo trên bản **c2b625d** hoàn tất từ tạo nháp đến gửi mô phỏng và đối chiếu được bốn request trong CloudWatch. [Run deploy](https://github.com/phungtran98/ai-delivery-assistant/actions/runs/52782220707/attempts/2) · [JUnit artifact](https://github.com/phungtran98/ai-delivery-assistant/actions/runs/52782220707/artifacts/18255235610) · [Log và trace demo](W7_STAGING_EVIDENCE.md).

**Known failures / trade-offs**

- Staging chạy một ECS task và RDS Single-AZ. Chi phí model trong trace còn trống vì task chưa có đơn giá.
- Rollback `v1 → v2 → v1` đã được mô phỏng local. Diễn tập trên AWS cần thêm một release thành công và workflow rollback trên nhánh mặc định.
- Cần chốt thời hạn token và quyền Generate ở backend trước khi mở rộng staging.

**Demo link** · [AI Delivery Assistant staging](https://ai-delivery-asistant.tigerz2h.click/) · [Readiness](https://ai-delivery-asistant.tigerz2h.click/api/readyz) · [Tài liệu demo và ảnh chụp](W7_Technical_Review_Draft.docx).

**PR link** · Điền sau khi mở PR.

**Next action** · Mở PR `w7` → `main`, đính kèm bộ bằng chứng và diễn tập rollback trên staging khi có bản phát hành kế tiếp.
