# Demo W6 cho mentor — Báo cáo tuần & PM duyệt (F03 + F04)

**Mở file này trên màn hình phụ hoặc chia sẻ màn hình khi demo.**  
Chương trình: AI Engineering Fast-Track V12 · Gate 3 · Tuần 6.

---

## Mở sẵn trước buổi demo

| Mục | URL / đường dẫn |
| --- | --- |
| Streamlit | http://127.0.0.1:8501/ |
| FastAPI Swagger | http://127.0.0.1:8000/docs |
| Mock Jira | http://127.0.0.1:8001/docs |
| Bằng chứng eval (nếu mentor hỏi số) | [W6_EVAL.md](W6_EVAL.md) · [w6_eval.json](w6_eval.json) |

**Ba terminal đang chạy** (từ thư mục gốc repo, cùng `.venv`):

```bash
.venv/bin/uvicorn app.mock_jira:app --port 8001
.venv/bin/uvicorn app.main:app --env-file .env --port 8000
.venv/bin/streamlit run app/ui/streamlit_app.py
```

**Một lần setup** (nếu máy mới hoặc DB trống):

```bash
docker compose up -d db
.venv/bin/python -m app.report_auth
.venv/bin/python app/rag/init_db.py
.venv/bin/python app/rag/ingest.py
```

---

## 30 giây — Giới thiệu (nói trước khi bấm)

Em xây **AI Delivery Assistant**: từ tài liệu dự án (RAG) và Jira mock (read-only), hệ thống **soạn báo cáo tuần có trích dẫn nguồn**. **PM** mở bản nháp, đối chiếu evidence, **duyệt đúng phiên bản** rồi mới **gửi mô phỏng** (F04: 100% thao tác gửi qua duyệt).

Luồng kỹ thuật: **Streamlit → FastAPI → pgvector + Jira mock → LLM → PostgreSQL** (phiên bản, evidence snapshot, lịch sử sự kiện).

**Số đã chấm** (lần chạy local 21/12/2026): workflow **10/10** (ngưỡng 9/10), lỗi chủ động **3/3**, sinh nháp mẫu **~5–9 giây** (MVP ≤ 2 phút).

---

## Kịch bản live (~12 phút)

### Bước 1 · Tạo nháp từ dữ liệu thật trong kit (3 phút)

1. Streamlit → tab **Weekly Report**.
2. Vai **BETA → Member**.
3. Sprint **12**, kỳ **16/11/2026 – 20/11/2026**.
4. **Generate draft**.

**Mentor cần thấy**

- Báo cáo có các mục tiến độ / blocker / rủi ro / hành động tiếp theo.
- **Chỉ số sprint** (fixture tại ngày chốt): **10 issue**, **2 đang Done**, **4 quá hạn**, **2 blocker**. (Jira mock không có lịch sử chuyển trạng thái → em ghi rõ “hiện đang Done”, không khẳng định hoàn tất trong kỳ.)
- Trạng thái **`draft`**, phiên bản **v1**.

**Nói thêm một câu:** Python tính overdue/blocker trên issue thô; LLM chỉ soạn văn bản và gắn mã nguồn; server kiểm tra schema và citation trước khi lưu.

---

### Bước 2 · Grounding — mở nguồn (2 phút)

1. Bấm **Review** (hoặc mở panel nguồn trên UI).
2. Bấm trích dẫn **`PM-04:0`** → đoạn về rủi ro vendor webhook (tài liệu PM).
3. Bấm **`BETA-103`** → snapshot issue trong nhóm Jira (blocker).

**Mentor cần thấy:** Mỗi nhận định gắn mã nguồn; evidence là **bản chụp lúc tạo báo cáo**, không phải đọc lại file đĩa sau này (v1 giữ nguyên dù sau đó ingest lại tài liệu).

---

### Bước 3 · Gate F04 — không gửi khi còn draft (1 phút)

**Nói:** Ở trạng thái `draft`, UI **không** cho PM “gửi báo cáo”. Nếu gọi API gửi trước duyệt → **409** `report_approval_required` (ca eval **W6-09**).

(Tuỳ chọn: mở Swagger **Reports** → thử `send` với bearer PM trên bản draft — chỉ khi mentor muốn xem HTTP.)

---

### Bước 4 · Member gửi duyệt → PM duyệt (3 phút)

1. Vẫn **Member** → **Submit for review** → **Confirm submission**.
2. Chuyển **BETA → PM** → mở **Pending review** (đúng báo cáo vừa gửi).
3. Đọc nhanh nháp + nguồn → **Approve** → **Confirm approval**.

**Mentor cần thấy:** Trạng thái **`approved`** trên phiên bản vừa duyệt; chỉ token **PM** mới approve/reject (member → 403).

---

### Bước 5 · Gửi mô phỏng + lịch sử (2 phút)

1. Vẫn **PM** → **Send approved report (simulation)**.
2. Mở **Review history**: chuỗi **`created` → `submitted` → `approved` → `sent`** (đúng version, đúng tài khoản).
3. Chuyển lại **Member**: chỉ thấy trạng thái đã gửi, không lặp thao tác PM.

**Nói:** Mỗi `(report_id, version)` chỉ một sự kiện `sent`; gửi lại cùng version trả về cùng event (idempotent).

---

### Bước 6 · Sửa sau duyệt → duyệt lại (1 phút)

1. **Edit** → thêm tiêu đề phụ ví dụ `## Ghi chú bản sửa` → **Save revision**.
2. **Review:** phiên bản mới (**v2**) về **`draft`**, cần submit + duyệt lại.

(Tuỳ chọn PM: **Changes since previous version** để so v1/v2.)

---

## Nếu mentor hỏi nhanh

| Câu hỏi | Trả lời ngắn |
| --- | --- |
| Khác W4/W5? | W4 = RAG Q&A; W5 = agent + Jira; **W6 = workflow báo cáo + lưu DB + PM review**. |
| Cô lập project? | Header demo `X-Allowed-Project` + SQL filter RAG + kiểm tra lại trên issue; đọc report cross-project → **404**. |
| Thiếu Jira hoặc RAG? | Retry; có thể lưu nháp **một phần** + `missing_sources`; **chặn send** dù đã approved. |
| Hết cả hai nguồn? | **503**, không gọi model / không ghi draft. |
| Model citation sai? | **502** sau retry; không ghi draft. |
| Tài liệu đổi sau khi tạo v1? | Tab **Documents** + incremental ingest; báo cáo cũ vẫn trỏ evidence cũ. |
| Auth production? | Bearer demo local (`python -m app.report_auth`); **W7** thay bằng auth thật. |

Chi tiết hơn: [W6_WORKFLOW_GUIDE.md](W6_WORKFLOW_GUIDE.md) · Câu hỏi code: [W6_PM_QUESTIONS.md](W6_PM_QUESTIONS.md).

---

## Đóng demo — chứng minh tự động (30 giây, tuỳ chọn)

```bash
.venv/bin/python scripts/evaluate_w6.py --output-dir /tmp/w6-demo-eval
```

Kết quả mong đợi: **10/10** workflow + **3/3** fault (so với file đã nộp: [W6_EVAL.md](W6_EVAL.md)).

Test pytest (offline, không cần model):

```bash
.venv/bin/pytest -q tests/test_w6_reports.py tests/test_w6_report_review.py tests/test_w6_report_generation.py tests/test_w6_weekly_report_ui.py
```

---

## Khi live lỗi

| Triệu chứng | Xử lý nhanh |
| --- | --- |
| 503 `report_review_not_configured` | Chạy lại `python -m app.report_auth`, restart API + Streamlit. |
| Generate timeout / 502 | Nói “upstream model”; chỉ mentor vào báo cáo **đã lưu** từ lần chạy eval, hoặc `GET /reports/{id}` với token member BETA. |
| DB connection | `docker compose up -d db`, kiểm tra `DATABASE_URL` trong `.env`. |
| Số issue khác 10 | Đúng project **BETA**, sprint **12**, đúng kỳ ngày; fixture kit là 10 issue sprint 12. |

**Fallback an toàn:** Mở [w6_walkthrough.md](w6_walkthrough.md) và [W6_EVAL.md](W6_EVAL.md) — demo bằng báo cáo đã tạo sẵn + JSON eval, không generate live.

---

## Checklist trước khi bật mic

- [ ] `docker compose ps` — DB healthy  
- [ ] Smoke đã PASS (hoặc ít nhất mock Jira + API health)  
- [ ] Streamlit mở tab **Weekly Report**, project **BETA**  
- [ ] (Tuỳ chọn) Xóa báo cáo test cũ hoặc chọn báo cáo mới để mentor thấy chuỗi sự kiện rõ  
- [ ] File này + [W6_EVAL.md](W6_EVAL.md) mở sẵn  

**Repo public / PR tuần 6:** gửi link PR kèm evidence folder `evidence/w6/` theo [weekly PR template](../weekly_pr_template.md).