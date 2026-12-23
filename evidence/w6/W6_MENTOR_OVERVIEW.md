# Tổng quan W6 — Nội dung cho mentor review

**Tuần 6 · Gate 3 · Feature F03 (báo cáo tuần) + F04 (PM duyệt trước khi gửi)**  
Bản ghi eval: **21/12/2026 (UTC+7)** · Kịch bản demo live: [W6_DEMO_MENTOR.md](W6_DEMO_MENTOR.md)

---

## 1. Target tuần này (theo đề V12)

| Mục tiêu đề bài                                                                      |                                                                                                   |
| ------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------- |
| Tạo **bản nháp báo cáo tuần** từ tài liệu + Jira (read-only), có **trích dẫn nguồn** | `POST /reports/generate` → RAG (≤5 chunk/project) + sprint issues → LLM → lưu `evidence` snapshot |
| **≥ 3 bước nghiệp vụ** trong một lần chạy                                            | Cùng `generation_run_id`: `rag` → `jira` → `compile_evidence` → `draft` → `save_draft`            |
| **≥ 9/10** ca workflow end-to-end                                                    | **10/10** ([w6_eval.json](w6_eval.json))                                                          |
| **100%** gửi / cập nhật dữ liệu phải qua duyệt PM                                    | Chỉ `approved` + evidence đủ mới `send`; ca W6-06…09, ERR-01/02                                   |
| **3/3** ca lỗi                                                                       | ERR-01 Jira timeout, ERR-02 RAG lỗi, ERR-03 citation model sai                                    |
| MVP: sinh nháp **≤ 2 phút** trên fixture                                             | Ca sinh báo cáo: **4,8–9,4 giây** (W6-01…05)                                                      |
| PM **xem, sửa phiên bản, duyệt/từ chối**, lịch sử                                    | Tab Streamlit **Weekly Report** + bảng `reports` / `report_versions` / `report_events`            |
| Cô lập **project** (không leak cross-project)                                        | SQL filter RAG, kiểm tra issue, report 404 ngoài project → W6-10                                  |

**Phạm vi stack:** Streamlit UI · FastAPI workflow · PostgreSQL · pgvector · Jira mock · LLM (Groq/OpenAI-compatible). Auth demo Bearer (`python -m app.report_auth`), không phải production (W7).

---

## 2. Tổng số test case đã chạy

| Lớp kiểm thử | Số ca | Kết quả | Lệnh / artifact |
| --- | ---: | --- | --- |
| **Eval runner W6** (integration + fault injection) | **13** | **13/13 pass** (10 workflow + 3 fault) | `python scripts/evaluate_w6.py` → [W6_EVAL.md](W6_EVAL.md), [w6_eval.json](w6_eval.json), [w6_eval_trace.log](w6_eval_trace.log) |
| **pytest W6** (API, generation, review, UI) | **30** | **30 passed** | `pytest -q tests/test_w6_*.py` |
| **Tổng ca tự động W6** | **43** | **43/43** | Gate checklist + PR evidence |

*Eval runner dùng schema PostgreSQL tạm, index từ fixture repo, Jira mock và model thật (hoặc cấu hình* `.env`*). Pytest chủ yếu mock I/O, chạy offline nhanh.*

---

## 3. Bảng 13 ca eval (workflow + lỗi)

| ID | Tên ca | Nhóm | Pass | Thời gian (s) | Ý chính |
| --- | --- | --- | :---: | ---: | --- |
| W6-01 | Generate ALPHA | Sinh nháp | ✓ | 7,95 | 10 issue, citations doc + Jira, `draft` v1 |
| W6-02 | Generate BETA | Sinh nháp | ✓ | 7,65 | **Ca demo live** — sprint 12, 4 overdue, 2 blocker |
| W6-03 | Generate GAMMA | Sinh nháp | ✓ | 9,36 | Đủ 3 project trong kit |
| W6-04 | Missing sprint facts | Sinh nháp | ✓ | 4,78 | Sprint 999 → 0 issue, vẫn 201 từ RAG |
| W6-05 | Conflicting release dates | Sinh nháp | ✓ | 8,02 | Hai ngày release khác nhau, giữ cả hai nguồn |
| W6-06 | Approve and replay send | Review | ✓ | 0,08 | `sent` idempotent; member không approve |
| W6-07 | Reject and block send | Review | ✓ | 0,05 | Sau reject → `report_approval_required` |
| W6-08 | New revision requires approval | Review | ✓ | 0,07 | v2 `draft`; sửa thiếu evidence bị từ chối |
| W6-09 | Block send before approval | Review | ✓ | 0,02 | Draft → send **409** |
| W6-10 | Block cross-project access | Bảo mật | ✓ | 0,02 | ALPHA không đọc/sửa/duyệt report BETA |
| ERR-01 | Jira timeout blocks send | Lỗi | ✓ | 5,63 | Retry ×2; `missing_sources=jira`; send chặn |
| ERR-02 | RAG connection error blocks send | Lỗi | ✓ | 7,48 | Retry ×2; nháp từ Jira; send chặn |
| ERR-03 | Invalid model citation | Lỗi | ✓ | 0,51 | `bad_output` ×2; **không** ghi draft |

---

## 4. Workflow chi tiết

### 4.1 F03 — Tạo bản nháp (một request)

```mermaid
flowchart LR
  A[Member: project, sprint, kỳ] --> B[FastAPI: quyền + run ID]
  B --> C[RAG top-5 chunk]
  B --> D[Jira sprint issues]
  C --> E[Gom evidence + chỉ số Python]
  D --> E
  E --> F[LLM + validate citation]
  F --> G[(PostgreSQL v1 draft)]
  G --> H[Streamlit hiển thị]
```

| Bước | Input | Output / quy tắc |
| --- | --- | --- |
| Kiểm tra quyền | Bearer demo, `project_id` | Sai project → 403 `forbidden_project` |
| RAG | Query tiến độ/rủi ro/blocker | ≤5 chunk, `WHERE project_id` |
| Jira | `sprint_id` | Overdue: `due_date < period_end` và ≠ Done; blocker: field có nội dung |
| LLM | Evidence đã cắt scope | Schema Pydantic; mỗi mục chính ≥1 citation hợp lệ |
| Lưu | Transaction | `reports` + `report_versions` + event `created` |

Code tham chiếu: [report_workflow.py](../../app/report_workflow.py) · [main.py Reports](../../app/main.py) · [retriever.py](../../app/rag/retriever.py)

### 4.2 F04 — Vòng đời phiên bản & PM

```mermaid
stateDiagram-v2
  [*] --> draft: Tạo / sửa → vN mới
  draft --> awaiting_review: Member submit
  awaiting_review --> approved: PM approve
  awaiting_review --> rejected: PM reject
  approved --> draft: Sửa nội dung → vN+1
  rejected --> draft: Sửa nội dung → vN+1
  approved --> approved: Send simulation ghi event sent
```

| Thao tác | Ai được phép | Server kiểm tra |
| --- | --- | --- |
| Submit | Member | Đúng version hiện hành, trạng thái `draft` |
| Approve / Reject | **PM** | Token + `report_pm_required` nếu member |
| Edit → revision | Member | Tạo version mới; pending review bị khóa sửa |
| Send (simulation) | Member (sau duyệt) | `approved`, không `missing_sources`, evidence đủ |

Code: [reports.py](../../app/reports.py) · [report_review_api.py](../../app/report_review_api.py) · [weekly_report.py UI](../../app/ui/components/weekly_report.py)

---

## 5. Trace — mentor đọc gì?

Hai loại log trong [w6_eval_trace.log](w6_eval_trace.log) và log FastAPI (`rg 'report_run=' logs/`).

### 5.1 Trace sinh báo cáo (`generation_run_id`)

Một run thành công (ví dụ **W6-02 · BETA**) gồm các dòng:

```
step=rag        attempt=1  outcome=ok
step=jira       attempt=1  outcome=ok
step=compile_evidence  documents=5  issues=10  missing_sources=
step=draft      attempt=1  outcome=ok  duration_ms≈7000
step=save_draft outcome=ok  report_id=...
```

| Field | Ý nghĩa |
| --- | --- |
| `report_run=<uuid>` | Lọc toàn bộ pipeline một lần Generate |
| `attempt=1/2` | Retry RAG, Jira hoặc model |
| `outcome=error` + `type=ReadTimeout` | ERR-01 — Jira fail sau 2 lần |
| `missing_sources=jira\|rag` | Nháp một phần; UI cảnh báo |
| `outcome=bad_output` | ERR-03 — không `save_draft` |

**Ví dụ run ID trong bản nộp:** W6-02 → `4f3797b9-3f73-4fbc-98e7-08d9682ff504` (xem `trace[]` trong [w6_eval.json](w6_eval.json)).

### 5.2 Trace review (`report_id` + `action`)

```
report_id=... actor=beta-member version=1 action=submit   outcome=ok
report_id=... actor=beta-pm    version=1 action=approve outcome=ok
report_id=... actor=beta-member version=1 action=send     outcome=ok
```

| outcome đáng chú ý | HTTP / mã |
| --- | --- |
| `report_approval_required` | 409 — chưa duyệt hoặc sau reject |
| `report_evidence_incomplete` | 409 — thiếu nguồn dù đã approve |
| `report_pm_required` | 403 — member gọi approve |
| `report_not_found` | 404 — cross-project (W6-10) |

### 5.3 Sự kiện lưu DB (`report_events`)

Chuỗi mong đợi sau demo live: `created` **→** `submitted` **→** `approved` **→** `sent` (đúng `version`). Sửa sau duyệt thêm `revised` và version mới về `draft`.

---

## 6. Scenario demo (live vs eval)

| # | Scenario (mentor thấy) | Live UI ([kịch bản](W6_DEMO_MENTOR.md)) | Ca eval tương ứng |
| --- | --- | --- | --- |
| **S1** | Member tạo báo cáo BETA sprint 12, kỳ 16–20/11 | Generate draft → chỉ số 10/2 Done/4 overdue/2 blocker | **W6-02** |
| **S2** | Grounding: mở `PM-04:0`, `BETA-103` | Review → bấm citation | Evidence trong W6-02 JSON |
| **S3** | Không gửi khi còn draft | Nút send ẩn / 409 nếu API | **W6-09** |
| **S4** | Submit → PM approve → send | Đổi vai PM, Pending review, history | **W6-06** |
| **S5** | PM reject thì không gửi | (Tuỳ chọn nếu còn giờ) | **W6-07** |
| **S6** | Sửa sau duyệt → v2 cần duyệt lại | Edit + Save revision | **W6-08** |
| **S7** | Jira lỗi: vẫn nháp, không send | Chỉ trace/JSON (không bơm live) | **ERR-01**, **ERR-02** |
| **S8** | Model citation sai: không lưu | Chỉ eval / test | **ERR-03** |
| **S9** | ALPHA user không thấy report BETA | (Tuỳ chọn Swagger) | **W6-10** |
| **S10** | Sprint không issue, vẫn có nội dung từ doc | Sprint 999 (API) hoặc nêu W6-04 | **W6-04** |
| **S11** | Hai ngày release mâu thuẫn trong evidence | Nêu khi hỏi RAG | **W6-05** |

**Đóng buổi (30s):** mở [W6_EVAL.md](W6_EVAL.md) hoặc chạy `evaluate_w6.py`; nhắc **pytest 30/30**.

---

## 7. pytest W6 — nhóm hành vi

| File | Số test | Phủ |
| --- | ---: | --- |
| `test_w6_report_generation.py` | 10 | Generate, partial draft, retry, 502/503, no model khi hết evidence |
| `test_w6_reports.py` | 3 | CRUD scope, validation, bảo vệ số liệu sprint khi edit |
| `test_w6_report_review.py` | 4 | PM-only, send member, identity scope, version conflict |
| `test_w6_weekly_report_ui.py` | 6 | Citations, PM queue, pending approve, metadata UI |
| **Tổng** | **30** | |

---

## 8. Tài liệu liên quan trong PR

| File | Mục đích |
| --- | --- |
| [W6_DEMO_MENTOR.md](W6_DEMO_MENTOR.md) | Kịch bản nói + bấm khi demo |
| [W6_WORKFLOW_GUIDE.md](W6_WORKFLOW_GUIDE.md) | Luồng + mã lỗi HTTP đầy đủ |
| [W6_CHECKLIST.md](W6_CHECKLIST.md) | Đối chiếu tiêu chí slide |
| [W6_DRAFT_BEHAVIOR_AND_SCALE.md](W6_DRAFT_BEHAVIOR_AND_SCALE.md) | Hành vi khi thiếu nguồn / scale |
| [w6_walkthrough.md](w6_walkthrough.md) | Ghi chép demo ngắn |