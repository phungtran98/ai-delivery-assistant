# Weekly Submission – W6

**Feature** · F03 + F04 — Báo cáo tuần và phê duyệt PM (kèm audit Admin cho demo).

**What I studied**

- Workflow nhiều bước (`generation_run_id`), retry có giới hạn, nháp thiếu nguồn và chặn gửi khi evidence không đủ.
- RAG (corpus đã ingest) tách khỏi Jira; Python tính overdue/blocked; LLM chỉ soạn nội dung có citation.
- Snapshot evidence theo phiên bản; regenerate tạo v2, không tự cập nhật v1 khi corpus đổi.

**What I built**

- `POST /reports/generate` và `regenerate`: rag → jira → compile_evidence → draft → save_draft; log `logs/ask.log`.
- Report API với Bearer demo; PM approve/reject/send; member submit; kiểm tra citation khi sửa tay.
- **Admin:** tra cứu report (UUID hoặc prefix), tab **Pipeline** (bảng step + filter) và **History** (review events + audit log).
- Streamlit Weekly Report: Report ID trên list, dialog submit/approve với nút màu (approve xanh, reject/cancel đỏ).
- Ba ca lỗi eval: ERR-01/02 thiếu nguồn vẫn draft nhưng chặn send; ERR-03 citation model sai → 502, không lưu DB.

**How to run** · [w6_walkthrough.md](w6_walkthrough.md) · Demo mentor: [W6_DEMO_MENTOR.md](W6_DEMO_MENTOR.md), [W6_MENTOR_OVERVIEW.md](W6_MENTOR_OVERVIEW.md).

**Results** · Eval runner: workflow **10/10**, lỗi mô phỏng **3/3** ([W6_EVAL.md](W6_EVAL.md), [w6_eval.json](w6_eval.json)). **37** pytest W6. Mentor P1: bearer toàn `/reports`, `send` cần `generation_run_id` ([W6_MENTOR_CODE_REVIEW.md](W6_MENTOR_CODE_REVIEW.md)).

**Known failures / trade-offs**

- Auth demo (Bearer + `X-Allowed-Project` trên mock Jira); không thông báo PM khi corpus đổi sau submit — cần regenerate hoặc quy trình reject.
- Báo cáo đã lưu giữ evidence snapshot; ingest doc mới không đụng v1 cho đến khi member regenerate.
- Pipeline trace đọc `logs/ask.log` local (không phải log tập trung production).

**Demo link** · Trang tổng hợp mentor (1 cột, scroll): [w6_mentor_demo_page.html](w6_mentor_demo_page.html) · Xem trên trình duyệt sau khi merge: [HTML preview (nhánh w6)](https://htmlpreview.github.io/?https://raw.githubusercontent.com/phungtran98/ai-delivery-assistant/w6/evidence/w6/w6_mentor_demo_page.html). Live app: Streamlit `http://127.0.0.1:8501` (tab Weekly report). Video ghi màn hình: chờ đính kèm.

**PR link** · Điền khi mở PR.

**Next action** · Mở PR `w6` → `main`, đính kèm link eval và video demo (Member → PM → Admin pipeline).