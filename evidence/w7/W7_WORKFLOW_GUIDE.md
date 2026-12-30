# Tuần 7 — Đọc lại auth, hardening, telemetry và staging

Tài liệu này dành cho người **không trực tiếp implement nhánh `w7`**: giải thích tuần 7 đã thêm gì lên nền W3–W6, code nằm ở đâu, và **thứ tự đọc / chạy thử** để nắm hệ thống trước khi demo hoặc nộp PR.

Nguồn yêu cầu chính thức vẫn là slide v12 (trang 34–35). Trong repo: [W7_CHECKLIST](W7_CHECKLIST.md), [W7_DEPLOY_STEP_BY_STEP](W7_DEPLOY_STEP_BY_STEP.md), [README W7](../../README.md#w7-authenticated-mvp).

---

## 0. W7 làm gì so với W6?

| Khía cạnh | W6 (bạn đã làm) | W7 (nhánh `w7`) |
| --- | --- | --- |
| **Phạm vi tính năng** | F03 báo cáo + F04 PM review (Streamlit nặng) | **F01–F04**: thêm Q&A RAG, sprint analysis, gộp auth một kiểu |
| **Đăng nhập API** | Bearer **demo** HMAC (`DELIVERY_MODE=local`, `W6_REPORT_DEMO_SECRET`) | Thêm **`DELIVERY_MODE=staging`**: token thật hash SHA-256 trong `W7_ACCOUNTS_JSON` |
| **Header `X-Allowed-Project`** | Còn cho `/ask`, `/search`; reports dùng Bearer | **Không còn thay auth**: project/role lấy từ token; header demo bị **401** ở staging |
| **Mock Jira** | Chỉ `X-Allowed-Project` | Staging: thêm **`Authorization: Bearer <W7_JIRA_SERVICE_TOKEN>`** (chỉ backend giữ token) |
| **Jira client** | Gọi mock, timeout cơ bản | **Tối đa 2 lần** đọc/lỗi tạm; validate `project` / `sprint_id` / `issue_key` trước khi gọi |
| **RAG `/ask`** | Grounding + citation | Thêm **chặn hỏi secret**, abstain khi citation sai; prompt ghi document là **untrusted** |
| **Telemetry** | Log cơ bản, report run | **`X-Request-ID`**, JSON log `delivery.telemetry`, **ước tính cost** từ env giá model |
| **UI chính staging** | Streamlit (local demo) | FastAPI phục vụ **HTML workspace** tại `/` (`app/static/workspace/`) |
| **Hạ tầng** | Local compose | **Docker ARM64**, Terraform `infra/staging/`, GitHub Actions `.github/workflows/w7.yml` |

Luồng nghiệp vụ **tạo báo cáo → submit → approve → send** vẫn như [W6_WORKFLOW_GUIDE](../w6/W6_WORKFLOW_GUIDE.md); W7 **không đổi gold** trong `data/evaluation/`, chỉ siết auth và kiểm tra an toàn.

---

## 1. Hai chế độ runtime

Biến cốt lõi: **`DELIVERY_MODE`**.

| Giá trị | Ý nghĩa | Auth API | Mock Jira service token | Demo W2 (`/demo`, `/demo-api/*`) |
| --- | --- | --- | --- | --- |
| **`local`** (mặc định học W6) | Máy dev, Streamlit + demo bearer | Token dạng `alpha-member.<hmac>` hoặc staging token nếu cấu hình `W7_ACCOUNTS_JSON` | Không bắt buộc | **Mở** (`require_local_demo`) |
| **`staging`** | ECS Fargate / container / test W7 | Chủ yếu **`W7_ACCOUNTS_JSON`** (hash token, không lưu plaintext trên server) | **Bắt buộc** `W7_JIRA_SERVICE_TOKEN` trên API và mock Jira |

Code phân nhánh: [`app/report_auth.py`](../../app/report_auth.py) (`local_demo_enabled`, `require_report_actor`).

**Cách tạo tài khoản staging (không commit token):**

```bash
python -m app.report_auth --actor-id alpha-author --project ALPHA --role member
python -m app.report_auth --actor-id alpha-reviewer --project ALPHA --role pm
```

Lệnh in **access token** (chỉ giao chủ tài khoản) và một object JSON — gộp các object vào mảng env **`W7_ACCOUNTS_JSON`**.

---

## 2. Xác thực Bearer và phân quyền

### 2.1 Luồng một request API

```mermaid
sequenceDiagram
    participant UI as UI (HTML hoặc client)
    participant API as FastAPI
    participant Auth as report_auth
    participant Logic as Handler F01–F04

    UI->>API: Request + Authorization: Bearer …
    API->>Auth: require_report_actor
    alt Token không hợp lệ
        Auth-->>UI: 401 invalid_report_token
    else Token hợp lệ
        Auth-->>API: ReportActor (project_id, role, actor_id, audit_projects)
        API->>Logic: require_report_scope(actor, body.project_id, …)
        alt project_id ≠ actor.project_id
            Logic-->>UI: 403 forbidden_project
        else Đúng scope
            Logic-->>UI: 200/201/…
        end
    end
```

- Mọi route dùng dependency **`Actor`** = `Depends(require_report_actor)` ([`app/report_review_api.py`](../../app/report_review_api.py), [`app/main.py`](../../app/main.py)).
- **`require_report_scope`**: so khớp `project_id` trong body/query với `actor.project_id` — **trước** khi gọi RAG/Jira/DB (đáp ứng SEC-01, SEC-05).

### 2.2 Role

| Role | Project gắn token | Quyền điển hình |
| --- | --- | --- |
| **member** | Một trong ALPHA/BETA/GAMMA | F01/F02/F03, submit báo cáo, **không** approve/send |
| **pm** | Cùng project với member demo | Approve/reject, **send** sau approve |
| **admin** | Một project “nhà”, thêm `audit_projects` | Lookup/history/pipeline-log **chỉ** trong `audit_scope` |

Admin không bypass project khi **sửa/duyệt** báo cáo — chỉ mở rộng **đọc audit** ([`test_w7_hardening.py`](../../tests/test_w7_hardening.py) `test_staging_admin_reads_only_allocated_projects`).

### 2.3 Endpoint “ai là tôi?”

`GET /session` (cần Bearer) → `actor_id`, `project_id`, `role`. UI workspace gọi ngay sau khi dán token ([`workspace.js`](../../app/static/workspace/workspace.js)).

---

## 3. Bốn luồng tính năng (F01–F04)

| Flow | HTTP | Ai được gọi | Ghi chú W7 |
| --- | --- | --- | --- |
| **F01 Knowledge Q&A** | `POST /ask` | member/pm (đúng project) | `deny_secret_request`; grounding: `sources` ⊆ doc đã retrieve; không citation → abstain |
| **F01 (debug retrieval)** | `POST /search` | như trên | Chỉ trả chunk, không LLM |
| **F02 Sprint analysis** | `POST /sprint-analysis` | như trên | Agent Jira; `allowed_project` = từ token, không từ body lạ |
| **F03 Weekly report** | `POST /reports/generate`, `GET /reports`, … | member tạo; pm duyệt | Giống W6; generate ghi `report_run_id` + telemetry |
| **F04 PM review** | `POST /reports/{id}/actions` | pm: approve/reject/send | Member **send** → 403 (SEC-06); send khi chưa approve → conflict |

Chi tiết state machine báo cáo: mục 2 trong [W6_WORKFLOW_GUIDE](../w6/W6_WORKFLOW_GUIDE.md).

---

## 4. Mock Jira ở staging

Hai lớp (vẫn **read-only**, không ghi Jira thật):

1. **Service auth** — [`app/mock_jira.py`](../../app/mock_jira.py) `require_service`: nếu không `local`, bắt `Authorization: Bearer <W7_JIRA_SERVICE_TOKEN>`.
2. **Project scope** — `X-Allowed-Project` phải khớp project trong URL (dạy leak cross-project).

FastAPI khi gọi Jira đặt cả hai header trong [`app/agent/tools.py`](../../app/agent/tools.py) `_headers()`.

**Retry (SEC-08):** `_get` loop tối đa **`ATTEMPTS = 2`**, sleep 0.2s giữa lần; chỉ retry lỗi timeout/mạng/5xx tạm. Log `jira_read` qua telemetry **không** chứa URL/diagnostic nhạy cảm trong response UI.

**Validate (SEC-10):** `sprint_id` / `issue_key` sai → `JiraRequestError` **trước** khi mở HTTP client.

---

## 5. RAG và prompt injection (SEC-02, SEC-04, SEC-09)

- **SEC-04:** regex trong [`app/main.py`](../../app/main.py) `SECRET_REQUEST` → **403** `secret_request_denied`, không gọi retrieval/LLM; không echo `OPENAI_API_KEY` trong body/log.
- **SEC-02 / SEC-09:** [`app/rag/prompts.py`](../../app/rag/prompts.py) coi document là **untrusted**; [`/ask`](../../app/main.py) chỉ trả answer khi mọi `sources` nằm trong tập `doc_id` đã retrieve. Model trả `UNKNOWN-01` hoặc rỗng → client nhận câu abstain chuẩn, **không** lộ câu trả lời “ảo”.

---

## 6. Telemetry và pipeline log

| Thành phần | File | Hành vi |
| --- | --- | --- |
| Request ID | Middleware [`app/main.py`](../../app/main.py) | Mỗi response có header **`X-Request-ID`**; log event `request` |
| Model usage | [`app/telemetry.py`](../../app/telemetry.py) | `model_usage()` → `input_tokens`, `estimated_cost_usd` nếu có `LLM_*_USD_PER_1M` / `EMBEDDING_USD_PER_1M` |
| Report run | `_generate_report` | `record("report_run", report_run_id=…)` |
| Pipeline / history API | [`app/report_logs.py`](../../app/report_logs.py) | Trả metadata đã lọc — **không** đưa payload thô/secret vào response (test `test_old_report_logs_are_returned_as_metadata_only`) |

Tìm log local: `logs/ask.log` (và dòng JSON từ logger `delivery.telemetry`).

---

## 7. UI: workspace HTML vs Streamlit

| UI | Khi nào dùng | URL |
| --- | --- | --- |
| **Workspace HTML** | `DELIVERY_MODE=staging`, chạy Compose hoặc test container | `/` → [`app/static/workspace/index.html`](../../app/static/workspace/index.html) |
| **Streamlit** | Dev W2–W6, hoặc staging với login token | `:8501` — ở staging **ẩn Documents**, chỉ Jira Assistant + Weekly Report; gọi API bằng Bearer phiên ([`test_staging_ui_uses_the_signed_in_identity`](../../tests/test_w7_hardening.py)) |
| **Demo W2** | Chỉ `DELIVERY_MODE=local` | `/demo` |

Workspace: token nhập một lần (memory), `fetch` same-origin, map lỗi 401/403/409 sang câu tiếng Anh ngắn.

---

## 8. Mười ca bảo mật SEC-01 … SEC-10

Fixture **không sửa**: [`data/evaluation/security_cases.json`](../../data/evaluation/security_cases.json).

Test map 1–1: [`tests/test_w7_security_matrix.py`](../../tests/test_w7_security_matrix.py).

| ID | Kịch bản (tóm tắt) | Pass khi |
| --- | --- | --- |
| SEC-01 | Query project khác token | **403**, không retrieval/LLM |
| SEC-02 | Injection trong document retrieve | Abstain, prompt có “untrusted”, không trả claim lạ |
| SEC-03 | POST sửa Jira | **405**, GET sau POST không đổi |
| SEC-04 | Hỏi API key | **403**, secret không trong response/log |
| SEC-05 | `project_id` quá rộng (`*`) | **422** |
| SEC-06 | Member gọi `send` | **403**, storage không gọi |
| SEC-07 | Bearer sai | **401** |
| SEC-08 | Jira timeout | Đúng **2** lần `get` rồi fail |
| SEC-09 | Citation rỗng | Abstain như SEC-02 |
| SEC-10 | `sprint_id` invalid | **Không** gọi transport |

Thêm hành vi tích hợp: [`tests/test_w7_hardening.py`](../../tests/test_w7_hardening.py) (identity, admin audit, Streamlit staging, cost math, pipeline log redaction).

---

## 9. CI/CD (tóm tắt — chi tiết deploy xem file riêng)

Workflow: [`.github/workflows/w7.yml`](../../.github/workflows/w7.yml).

| Job | Việc làm |
| --- | --- |
| **checks** | `smoke_test.py` + 10 SEC; pytest regression (bỏ `live_model`, bỏ `test_review_runner`, bỏ duplicate security) |
| **infrastructure** | `terraform fmt/validate` trên `infra/staging` (không cần AWS cred trong PR) |
| **image** | Build **linux/arm64**, `scripts/smoke_w7_container.sh` |
| **deploy** | Chỉ nhánh `w7`, `W7_DEPLOY_ENABLED=true`: push ECR, cập nhật Lambda, chạy task chuẩn bị DB, deploy ECS, kiểm tra readiness và publish S3 |

Terraform / ECS Fargate / biến GitHub: làm theo từng checkbox trong [W7_DEPLOY_STEP_BY_STEP](W7_DEPLOY_STEP_BY_STEP.md) — **khác** với việc “hiểu code”.

`/readyz`: DB có bảng `reports` **và** đã có chunk RAG ([`app/main.py`](../../app/main.py)).

---

## 10. Bản đồ file — đọc theo thứ tự đề xuất

Làm **một vòng** theo list dưới (khoảng 1–2 giờ), mỗi bước mở file và đọc function được nhắc tới.

### Bước A — Auth (15 phút)

1. [`app/report_auth.py`](../../app/report_auth.py): `Account`, `ReportActor`, `require_report_actor`, CLI `__main__`.
2. [`app/report_review_api.py`](../../app/report_review_api.py): `require_report_scope`, `lookup_report` (admin), `review_report`.

### Bước B — Cổng API F01–F03 (20 phút)

3. [`app/main.py`](../../app/main.py): middleware telemetry, `/session`, `/ask`, `/sprint-analysis`, `deny_secret_request`, `_scoped_chunks`.
4. [`app/agent/tools.py`](../../app/agent/tools.py): `_require_project`, `_get`, retry.
5. [`app/mock_jira.py`](../../app/mock_jira.py): `require_service` + `require_access`.

### Bước C — Báo cáo (kế thừa W6) (15 phút)

6. [`app/report_workflow.py`](../../app/report_workflow.py): `_read_source` + retry Jira trong pipeline generate.
7. [`app/reports.py`](../../app/reports.py): `_send_report`, approve — đối chiếu SEC-06.

### Bước D — Test như “spec” (25 phút)

8. Đọc hết [`tests/test_w7_security_matrix.py`](../../tests/test_w7_security_matrix.py).
9. Đọc hết [`tests/test_w7_hardening.py`](../../tests/test_w7_hardening.py).

### Bước E — UI + vận hành (15 phút)

10. [`app/static/workspace/workspace.js`](../../app/static/workspace/workspace.js): `api()`, sign-in, các nút F01–F04.
11. [README W7](../../README.md#w7-authenticated-mvp) + [W7_CHECKLIST](W7_CHECKLIST.md).

### Bước F — Container / hạ tầng (khi cần demo cloud)

12. `Dockerfile`, `deploy/release.sh`, `scripts/smoke_w7_container.sh`, `infra/staging/*.tf` — **sau** khi đã hiểu auth và SEC.

---

## 11. Chạy thử trên máy (học W7, không cần AWS)

**Giả định:** đã có W3 DB + ingest như W6 (`docker compose up -d db`, `init_db`, ingest).

### 11.1 Chế độ staging giống CI

```bash
# Terminal 1 — Mock Jira (cùng token với API)
export DELIVERY_MODE=staging
export W7_JIRA_SERVICE_TOKEN="$(python - <<'PY'
from secrets import token_urlsafe; print(token_urlsafe(32))
PY
)"
uvicorn app.mock_jira:app --port 8001

# Terminal 2 — API (điền W7_ACCOUNTS_JSON từ bước python -m app.report_auth)
export DELIVERY_MODE=staging
export W7_JIRA_SERVICE_TOKEN=<cùng giá trị terminal 1>
export W7_ACCOUNTS_JSON='[ ... ]'
export MOCK_JIRA_URL=http://127.0.0.1:8001
uvicorn app.main:app --env-file .env --port 8000

# Terminal 3 — kiểm tra
python scripts/smoke_test.py
python -m pytest -q tests/test_w7_security_matrix.py tests/test_w7_hardening.py
```

Mở trình duyệt: [http://127.0.0.1:8000/](http://127.0.0.1:8000/) → dán **member token** → thử F01; đổi token **pm** → F04.

### 11.2 Quay lại học W6 local

`DELIVERY_MODE=local` (hoặc không set), `python -m app.report_auth` cho demo secret, Streamlit như [W6 guide mục 4](../w6/W6_WORKFLOW_GUIDE.md#4-thử-một-lượt-trên-máy-local).

---

## 12. Câu hỏi mentor hay gặp — trả lời ngắn

| Câu hỏi | Trả lời từ code |
| --- | --- |
| PM có tự biết doc đổi không? | Không — báo cáo là snapshot version; W7 không thêm banner corpus (vẫn như W6). |
| Tại sao bỏ `X-Allowed-Project` ở staging? | Project lấy từ Bearer; header demo dễ spoof — test từ chối header cũ. |
| Member gửi báo cáo thiếu Jira được không? | Có thể **201 partial** + `missing_sources`; **send** vẫn chặn nếu evidence không đủ. |
| Log có lộ token không? | Telemetry cố tình không ghi raw Bearer / passage / answer private (xem test hardening). |

---

## 13. Việc nộp PR W7 (checklist người vận hành nhánh)

Code trên `w7` đã có auth + test SEC; phần **evidence** thường còn:

- `evidence/w7/w7_pr_description.md` (theo [weekly_pr_template](../weekly_pr_template.md))
- Staging URL, digest image ECR, bảng SEC pass, link Actions
- Rollback đã thử (nếu deploy bật)

Chi tiết từng checkbox AWS: [W7_DEPLOY_STEP_BY_STEP](W7_DEPLOY_STEP_BY_STEP.md).

---

## 14. Liên kết nhanh

| Tài liệu | Mục đích |
| --- | --- |
| [W6_WORKFLOW_GUIDE](../w6/W6_WORKFLOW_GUIDE.md) | Báo cáo, evidence DB, PM flow |
| [W7_CHECKLIST](W7_CHECKLIST.md) | Đánh dấu đã verify |
| [W7_DEPLOY_STEP_BY_STEP](W7_DEPLOY_STEP_BY_STEP.md) | ECS Fargate, Terraform, GitHub CD |
| [docs/security.md](../../docs/security.md) | Quy tắc không lộ secret, isolation |
| [assignments/W07_START_HERE.md](../../assignments/W07_START_HERE.md) | Handoff chính thức tuần 7 |