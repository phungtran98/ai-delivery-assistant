# W6 — Workflow kiến trúc (F03 + F04)

Tài liệu này mô tả **luồng thực thi trên code hiện tại**, kèm **tên hàm / endpoint** được gọi. Nguồn truth: `app/report_workflow.py`, `app/reports.py`, `app/report_review_api.py`, `app/main.py`, `app/ui/components/weekly_report.py`, `scripts/evaluate_w6.py`.

---

## Tổng quan thành phần

```mermaid
flowchart LR
  subgraph UI["Streamlit"]
    WR["weekly_report.render_weekly_report"]
    REQ["_request → httpx + demo_token"]
  end
  subgraph API["FastAPI app.main"]
    GEN["generate_report"]
    CR["create_report"]
    GET["get_report"]
  end
  subgraph REV["report_review_api"]
    LST["list_project_reports"]
    HIS["read_report_history"]
    ED["revise_report"]
    ACT["review_report"]
  end
  subgraph CORE["Nghiệp vụ"]
    GD["report_workflow.generate_draft"]
    DB["reports.* → PostgreSQL"]
  end
  WR --> REQ
  REQ --> GEN & LST & HIS & ED & ACT
  GEN --> GD --> DB
  CR --> DB
  GET --> DB
  LST & HIS & ED & ACT --> DB
```

| Lớp | Vai trò |
| --- | --- |
| **Auth** | `report_auth.require_report_actor` (Bearer demo) · `require_report_scope(actor, project_id, …)` |
| **F03** | `generate_draft` — RAG + Jira + LLM + lưu nháp |
| **F04** | `edit_report` · `apply_report_action` — state machine + audit |
| **DB** | `app/reports.sql` — `reports`, `report_versions`, `report_events` |

---

## F03 — Tạo bản nháp (`POST /reports/generate`)

### Luồng chi tiết (một `generation_run_id`)

```mermaid
flowchart TD
  START(["Client / UI / eval"])
  START --> A["main.generate_report<br/>require_report_scope"]
  A --> B["uuid4 → run_id"]
  B --> C["report_workflow.generate_draft(scope, run_id, actor_id)"]

  C --> D["set_allowed_project trong _jira_evidence"]
  C --> R1["_read_source('rag', …)<br/>→ _document_evidence"]
  R1 --> R1A["search_similar(query, project_id, top_k=5)"]
  R1A --> R1B["DocumentEvidence × N"]

  C --> J1["_read_source('jira', …)<br/>→ _jira_evidence"]
  J1 --> J1A["jira.get_sprint_issues(project, sprint_id)"]
  J1A --> J1B["sprint_health_evidence(issues, period_end)"]
  J1B --> J1C["JiraEvidence × M"]

  R1B --> MERGE["evidence_ref → map ref → item"]
  J1C --> MERGE
  MERGE --> CHK{ "Có evidence?" }
  CHK -->|Không| FAIL503["raise ReportSourcesUnavailable<br/>→ HTTP 503"]
  CHK -->|Có| LLM

  subgraph LLM["Soạn nhận định (≤2 lần)"]
    LLM --> G1["generate_report_sections(REPORT_PROMPT, context_json)"]
    G1 --> V1["facts_supported(text, sources)<br/>kiểm tra refs ⊆ evidence"]
    V1 -->|bad_output / timeout| G1
    V1 -->|OK| BUILD
    V1 -->|Lỗi + đủ nguồn| ERR502["LLMError → HTTP 502"]
    V1 -->|Lỗi + thiếu nguồn| FB["partial_fallback ReportSections"]
    FB --> BUILD
  end

  BUILD["Ghép markdown:<br/>## Sprint tại ngày chốt (health)<br/>## Tiến độ … + cite [refs]"]
  BUILD --> SAVE["reports.save_draft(ReportCreate, actor_id, run_id, missing_sources)"]
  SAVE --> SNAP["_snapshot → report_versions"]
  SAVE --> EVT["_event(..., 'created')"]
  SAVE --> OK(["ReportResponse status=draft"])
```

**Retry / trace:** `_read_source` và vòng LLM ghi log `report_run=<run_id> step=<rag|jira|draft> attempt=…`.

**Nguồn thiếu một phần:** vẫn `save_draft` với `missing_sources=['rag'|'jira']`, nội dung có `**Thiếu nguồn:**`; `apply_report_action(send)` sau này bị `report_evidence_incomplete`.

---

## F04 — State machine & duyệt

### Trạng thái (`reports.status` / `report_versions.status`)

```mermaid
stateDiagram-v2
  [*] --> draft: save_draft / generate_draft\n_event: created
  draft --> awaiting_review: apply_report_action(submit)\n_event: submitted
  awaiting_review --> approved: apply_report_action(approve)\nrole=pm · event: approved
  awaiting_review --> rejected: apply_report_action(reject)\nrole=pm · event: rejected
  draft --> draft: edit_report\nversion++ · event: revised
  approved --> draft: edit_report\nversion++ · event: revised
  rejected --> draft: edit_report\nversion++ · event: revised
  approved --> approved: apply_report_action(send)\n_send_report · event: sent
```

| Hành động | API | Hàm DB | Điều kiện chính |
| --- | --- | --- | --- |
| Sửa | `PATCH /reports/{id}` | `edit_report` | `revision_supported`; không khi `awaiting_review` |
| Gửi duyệt | `POST …/actions` `submit` | `apply_report_action` | `status == draft` |
| Duyệt / Từ chối | `POST …/actions` | `review_report` → PM only | `status == awaiting_review` |
| Gửi mô phỏng | `POST …/actions` `send` | `_send_report` | `approved` + evidence đủ + unique `sent` / version |

**Cô lập project:** mọi đọc/ghi qua `_scoped_report(report_id, actor.project_id)` hoặc `find_report(…, project_id)` → sai project = `404 report_not_found`.

---

## API map (FastAPI)

| Method | Path | Handler | Gọi tới |
| --- | --- | --- | --- |
| POST | `/reports/generate` | `main.generate_report` | `generate_draft` |
| POST | `/reports` | `main.create_report` | `save_draft` (client tự đưa content) |
| GET | `/reports/{id}` | `main.get_report` | `find_report` |
| GET | `/reports` | `list_project_reports` | `list_reports` |
| GET | `/reports/{id}/history` | `read_report_history` | `report_history` |
| PATCH | `/reports/{id}` | `revise_report` | `edit_report` |
| POST | `/reports/{id}/actions` | `review_report` | `apply_report_action` |

Dependency chung: `require_report_actor` → `ReportActor` (Bearer `demo_token(ReportActor)`).

---

## Streamlit — Weekly Report UI

```mermaid
sequenceDiagram
  participant U as User
  participant ST as render_weekly_report
  participant HX as _request (httpx)
  participant API as FastAPI

  U->>ST: Project + Member/PM
  alt Member
    ST->>ST: _generate → form
    ST->>HX: POST /reports/generate
    HX->>API: generate_report
  end
  ST->>HX: GET /reports
  HX->>API: list_project_reports
  ST->>HX: GET /reports/{id}/history
  HX->>API: read_report_history
  ST->>ST: _summary · sprint_health_evidence (UI)
  ST->>ST: _review_controls
  opt submit / approve / send
    ST->>HX: POST /reports/{id}/actions
    HX->>API: review_report
  end
  opt save revision
    ST->>HX: PATCH /reports/{id}
    HX->>API: revise_report
  end
  ST->>ST: _render_report_body · _evidence (toggle Jira → Documents)
```

---

## Eval Gate 3 (`scripts/evaluate_w6.py`)

```mermaid
flowchart LR
  E["main()"] --> S["CREATE SCHEMA w6_eval_*"]
  S --> SQL["reports.sql"]
  S --> TC["TestClient(app) + mock_jira"]
  TC --> RUN["run_cases"]
  RUN --> W6["W6-01…10: generate_and_check · approve_and_send …"]
  RUN --> ERR["ERR-01…03: patch jira / search_similar / generate_report_sections"]
  RUN --> OUT["evidence/w6/w6_eval.json + w6_eval_trace.log"]
```

---

## Xử lý lỗi (tóm tắt)

| Tình huống | Hàm / điểm chặn | HTTP / hành vi |
| --- | --- | --- |
| Cả RAG và Jira fail | `generate_draft` → không evidence | `ReportSourcesUnavailable` → **503** |
| LLM sai ref / fact | `facts_supported` / refs | **502** `bad_output` (không lưu nếu đủ nguồn) |
| Jira hoặc RAG một nguồn | `missing_sources` + partial fallback | **201** draft; send → **409** `report_evidence_incomplete` |
| Gửi trước duyệt | `_send_report` | **409** `report_approval_required` |
| Member approve | `review_report` | **403** `report_pm_required` |
| Cross-project | `_scoped_report` | **404** `report_not_found` |

---

## Liên quan W3–W5 (read-only trong F03)

| Nhu cầu | Hàm |
| --- | --- |
| Chunk tài liệu theo project | `search_similar` (`app/rag/retriever.py`) |
| Issue sprint | `jira.get_sprint_issues` (`app/agent/tools.py`) |
| Overdue / blocked | `sprint_health_evidence` (`app/agent/analyze.py`) |
| Context project cho Jira header | `set_allowed_project` (`app/agent/context.py`) |

---

*Cập nhật theo repo tại thời điểm viết; khi đổi tên hàm, sửa diagram tương ứng.*