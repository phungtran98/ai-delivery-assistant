```
# Tuần 6 — Từ dữ liệu dự án đến báo cáo PM duyệt
```

W6 kết hợp **RAG của W3–W4** và **Jira mock của W5** để soạn báo cáo tuần (F03). PM mở bản nháp, kiểm tra bằng chứng và duyệt đúng phiên bản. FastAPI quyết định phiên bản nào được gửi mô phỏng (F04).

| Thành phần | Trách nhiệm |
| --- | --- |
| **Streamlit · Weekly Report** | Tạo và mở báo cáo, hiển thị tóm tắt sprint, dẫn PM từ trích dẫn đến bằng chứng, cho sửa và gửi duyệt. |
| **FastAPI · Report workflow** | Kiểm tra phạm vi dự án, lấy RAG rồi Jira, gom bằng chứng, gọi model, kiểm tra kết quả và lưu nháp. |
| **RAG + pgvector** | Tìm tối đa 5 chunk liên quan đã được index trong dự án. |
| **Jira mock** | Trả danh sách issue theo project và sprint qua API chỉ đọc. Python tính số liệu sprint từ danh sách này. |
| **LLM** | Soạn các mục tiếng Việt theo schema và gắn mã nguồn cho từng nhận định. |
| **PostgreSQL** | Lưu bản hiện hành, từng phiên bản, đoạn trích và lịch sử quyết định. |

## 1. Luồng tạo và lưu bản nháp

```mermaid
sequenceDiagram
    actor Member as Member
    participant UI as Streamlit
    participant API as FastAPI
    participant RAG as RAG và pgvector
    participant Jira as Jira mock
    participant LLM as LLM
    participant DB as PostgreSQL

    Member->>UI: Chọn project, sprint, kỳ báo cáo
    UI->>API: POST /reports/generate
    API->>API: Kiểm tra project và tạo run ID
    API->>RAG: Truy xuất tối đa 5 chunk theo project
    RAG-->>API: Đoạn trích hoặc kết quả lỗi
    API->>Jira: Đọc danh sách issue theo project và sprint
    Jira-->>API: Issue hoặc kết quả lỗi
    API->>API: Gom bằng chứng và tính chỉ số từ Jira
    alt Có bằng chứng sử dụng được
        API->>LLM: Kỳ báo cáo, bằng chứng và nguồn bị thiếu
        LLM-->>API: Các mục báo cáo kèm mã nguồn
        API->>API: Kiểm tra schema và mã nguồn
        alt Kết quả hợp lệ
            API->>DB: Lưu reports và snapshot v1 trong một giao dịch
            DB-->>API: Bản nháp đã lưu
            API-->>UI: HTTP 201, report ID, run ID và cảnh báo nếu có
        else Kết quả vẫn sai sau lần thử lại
            API-->>UI: HTTP 502 và run ID
        end
    else Hết bằng chứng sử dụng được
        API-->>UI: HTTP 503 và run ID
    end
```

### Đầu vào và truy xuất

1. Member nhập `project_id`, `sprint_id`, `period_start` và `period_end`. FastAPI kiểm tra định dạng, thứ tự ngày và header demo `X-Allowed-Project` khớp project trong yêu cầu. Chỉ sau bước này workflow mới tạo `generation_run_id` và đọc nguồn.
2. RAG tạo embedding cho câu truy vấn về tiến độ, mốc bàn giao, rủi ro và blocker. PostgreSQL lọc `project_id` trong câu truy vấn trước khi trả top 5. Workflow còn kiểm tra lại project trên các chunk nhận được. **Documents** đã chuẩn bị index từ trước. Khi chỉnh một tài liệu, incremental ingest cập nhật các chunk chịu ảnh hưởng để lần tạo báo cáo kế tiếp đọc nội dung mới.
3. Workflow gọi `get_sprint_issues(project_id, sprint_id)`. Jira mock dùng project từ ngữ cảnh đã kiểm tra và trả issue theo sprint. Workflow kiểm tra lại project và sprint trên issue trước khi dùng.

Mã liên quan nằm ở [endpoint tạo báo cáo](../../app/main.py), [report workflow](../../app/report_workflow.py), [RAG retriever](../../app/rag/retriever.py), [incremental ingest](../../app/rag/ingest.py) và [tool Jira](../../app/agent/tools.py).

### Tính số liệu và soạn báo cáo

- **Overdue** là issue có hạn nhỏ hơn `period_end` và trạng thái khác `Done`. Hạn đúng bằng ngày chốt chưa được tính là quá hạn.
- **Blocked** được tính từ trường `blocker` có nội dung. Một issue có thể xuất hiện ở cả hai nhóm.
- **Done** đếm trạng thái đang lưu trong Jira. Vì Jira mock chỉ có trạng thái hiện tại, báo cáo ghi “hiện đang Done” và ghi nhận thiếu lịch sử để xác định thời điểm chuyển trạng thái.
- **Sprint rỗng** là một phản hồi thành công của Jira. Nếu RAG còn bằng chứng, hệ thống có thể lưu báo cáo với 0 issue và nêu rõ danh sách Jira rỗng. Jira lỗi là trường hợp thiếu nguồn và giao diện không hiển thị số liệu sprint từ nguồn đó.

Python tính các số trên từ issue thô. Model nhận bằng chứng đã giới hạn phạm vi và soạn `progress`, `completed`, `blockers`, `risks`, `next_actions` và `missing_facts`. Mỗi nhận định ở năm mục đầu phải có ít nhất một mã nguồn. Prompt yêu cầu giữ cả hai nguồn khi dữ kiện mâu thuẫn và ghi rõ hành động nào chỉ là đề xuất.

Server kiểm tra JSON bằng Pydantic, đối chiếu mọi mã nguồn với tập bằng chứng của lần chạy và yêu cầu ít nhất một trích dẫn tài liệu khi đã lấy được tài liệu. PM vẫn đối chiếu nhận định với đoạn trích thật để kiểm tra ý nghĩa. [Quy tắc sprint](../../app/agent/analyze.py) · [Schema API](../../app/schemas.py) · [Gọi model](../../app/services/llm.py)

### Bằng chứng và dữ liệu được lưu

| Trường | Dùng để làm gì |
| --- | --- |
| `report_id` | Mở lại báo cáo qua API hoặc chọn trong Streamlit. |
| `generation_run_id` | Tìm các bước RAG, Jira, model và lưu nháp trong trace. Bản nháp gửi trực tiếp qua `POST /reports` có thể chưa có run ID. |
| `sources` | Danh sách mã tài liệu và mã issue để đọc nhanh. |
| `evidence` | Bản chụp nguồn. Tài liệu lưu `doc_id`, `chunk_index`, `source_path`, `passage`. Jira lưu `issue_key`, `status`, `due_date` và `blocker`. |
| `missing_sources` | Danh sách nguồn còn thiếu, ví dụ `["jira"]`. UI dùng để cảnh báo và server dùng để kiểm tra thao tác gửi. |
| `version`, `status` | Phiên bản hiện hành và trạng thái review. Nháp mới bắt đầu ở v1, `draft`. |
| `created_at`, `updated_at` | Mốc tạo và mốc thay đổi gần nhất. Lúc tạo nháp, hai mốc bằng nhau. |

Ví dụ trong báo cáo BETA, trích dẫn `PM-04:0` mở ngay đoạn đã lưu về rủi ro vendor webhook. Khi tài liệu được sửa và ingest lại, báo cáo v1 vẫn trỏ về đoạn trích đã dùng lúc tạo v1. Kết quả sprint có thể đối chiếu với các issue Jira đã lưu kèm báo cáo. [Tài liệu mẫu PM-04](../../data/documents/PM-04_beta_weekly_project_notes.txt) · [Giao diện báo cáo](../../app/ui/components/weekly_report.py)

## 2. Luồng PM xem, duyệt và gửi

```mermaid
stateDiagram-v2
    state "draft" as Draft
    state "awaiting_review" as Pending
    state "approved" as Approved
    state "rejected" as Rejected

    [*] --> Draft: Tạo v1
    Draft --> Pending: submit phiên bản hiện hành
    Pending --> Approved: PM approve
    Pending --> Rejected: PM reject
    Draft --> Draft: Sửa và tạo phiên bản mới
    Approved --> Draft: Sửa và tạo phiên bản mới
    Rejected --> Draft: Sửa và tạo phiên bản mới
    Approved --> Approved: send đủ điều kiện ghi sent
```

Sơ đồ theo dõi **phiên bản hiện hành**. Khi tạo vN+1, vN vẫn có nội dung và lịch sử riêng. Thao tác **Send approved report (simulation)** ghi sự kiện `sent` cho phiên bản đã duyệt, nên trạng thái phiên bản vẫn là `approved`.

1. **Member gửi duyệt.** Trong **Weekly Report**, chọn bản nháp và bấm **Submit for review**. API kiểm tra đúng phiên bản hiện hành và chuyển sang `awaiting_review`.
2. **PM kiểm tra và quyết định.** Chọn vai **PM** trong cùng project. Màn hình mở **Pending review** trước, cho thấy phiên bản, chỉ số sprint, nguồn thiếu và ai gửi duyệt. Bấm trích dẫn để mở đúng thẻ Documents hoặc Jira. PM bấm **Approve** hoặc **Reject**, có thể ghi nhận xét.
3. **Server ghi quyết định.** API review xác thực bearer token demo, lấy người dùng, vai trò và project từ token. Chỉ vai `pm` gọi được `approve` và `reject`. Trong cùng một giao dịch, server kiểm tra phiên bản và trạng thái, cập nhật `reports` và `report_versions`, cập nhật `updated_at` rồi thêm sự kiện vào `report_events`.
4. **Sửa hoặc gửi.** Khi nội dung thực sự thay đổi, server tạo phiên bản mới ở `draft` để duyệt lại. Phiên bản đang chờ duyệt được khóa chỉnh sửa. Để gửi, server kiểm tra lại project, phiên bản hiện hành, trạng thái `approved`, danh sách nguồn thiếu và bằng chứng đã lưu. Bấm gửi lại cùng phiên bản trả về chính sự kiện gửi đã ghi.

| Bảng | Vai trò |
| --- | --- |
| `reports` | Thông tin report và nội dung, bằng chứng, trạng thái của bản hiện hành. |
| `report_versions` | Nội dung và bằng chứng theo khóa `report_id + version`. Bản lịch sử giữ nội dung của lần PM đã xem. |
| `report_events` | Các sự kiện `revised`, `submitted`, `approved`, `rejected`, `sent`, kèm người thao tác, phiên bản, thời gian và nhận xét. |

Server dùng khóa dòng `SELECT … FOR UPDATE` để xử lý an toàn khi hai người thao tác cùng lúc. PostgreSQL có chỉ mục duy nhất cho sự kiện `sent` theo `report_id + version`. Thời điểm PM duyệt là `occurred_at` của event `approved`. `updated_at` có thể thay đổi khi báo cáo được chỉnh sửa hoặc gửi sau đó. [Schema PostgreSQL](../../app/reports.sql) · [Giao dịch review](../../app/reports.py) · [API review](../../app/report_review_api.py)

## 3. Xử lý lỗi và cách kiểm tra

### Retry ở bước tạo báo cáo

| Bước | Cấu hình hiện tại | Xử lý |
| --- | --- | --- |
| **RAG** | Timeout 12 giây cho từng thao tác embedding, kết nối DB và câu truy vấn. | Thử lại một lần khi gặp lỗi kết nối hoặc HTTP tạm thời. Index trống được ghi là thiếu nguồn. |
| **Jira** | HTTP client timeout 10 giây. | Thử lại một lần cho lỗi truyền tải hoặc các mã tạm thời như 408, 429 và 5xx. Khi vẫn lỗi, tiếp tục với tài liệu nếu còn bằng chứng. |
| **Model** | Timeout 25 giây mỗi lần gọi, SDK tắt retry ngầm. | Thử lại một lần khi timeout, rate limit, JSON sai schema hoặc mã nguồn không hợp lệ. Lỗi upstream tổng quát dừng ngay. |

Một nguồn lỗi sau lần thử lại nhưng nguồn kia vẫn có bằng chứng thì API có thể trả **201** với bản nháp một phần. Bản nháp này có `missing_sources` và cảnh báo khi mở. PM vẫn xem được; dù đã duyệt, thao tác gửi vẫn bị chặn. Khi cả hai nguồn đều không cho bằng chứng sử dụng được, server trả **503** trước khi gọi model.

### Mã lỗi khi gọi API

| Tình huống | HTTP và mã lỗi | Cách xem lại |
| --- | --- | --- |
| Đầu vào sai kiểu hoặc kỳ báo cáo đảo ngày | **422** · lỗi validation | Kiểm tra trường báo trong response. |
| Header project thiếu hoặc sai ở API tạo nháp | **403** · `forbidden_project` | Đối chiếu `X-Allowed-Project` với project trong body. |
| Token review thiếu hoặc sai, hoặc tài khoản không phải PM khi duyệt | **401** · `invalid_report_token` hoặc **403** · `report_pm_required` | Mở đúng tài khoản demo và đúng project. |
| Report không tìm thấy trong project của người gọi | **404** · `report_not_found` | Kiểm tra ID và project đang chọn. |
| Phiên bản cũ, sai trạng thái hoặc báo cáo đang chờ duyệt | **409** · `report_version_changed`, `report_invalid_transition` hoặc `report_under_review` | Mở lại phiên bản hiện hành và xem trạng thái. |
| Gửi trước duyệt hoặc bản đã duyệt còn thiếu nguồn | **409** · `report_approval_required` hoặc `report_evidence_incomplete` | Xem quyết định PM và cảnh báo bằng chứng. Khi nguồn phục hồi, tạo báo cáo có đủ dữ liệu để review lại. |
| Model sai đầu ra hoặc lỗi upstream | **502** · `bad_output` hoặc `upstream` | Lọc log theo run ID, xem bước `draft`. |
| Model timeout hoặc vượt giới hạn | **504** · `timeout` hoặc **429** · `rate_limit` | Xem số lần thử trong trace. |
| Danh tính demo review thiếu cấu hình | **503** · `report_review_not_configured` | Chạy `python -m app.report_auth` và khởi động lại API cùng Streamlit để hai dịch vụ nạp cấu hình. |
| Không còn bằng chứng hoặc PostgreSQL lưu báo cáo gặp lỗi | **503** · `report_sources_unavailable` hoặc `report_storage_unavailable` | Kiểm tra log theo run ID và kiểm tra nguồn hoặc DB tương ứng. |

**Trace kỹ thuật** theo `generation_run_id` có các bước `rag`, `jira`, `compile_evidence`, `draft` và `save_draft`. Log ghi lượt thử, loại lỗi và thời gian xử lý. **Lịch sử duyệt** theo `report_id + version` cho biết ai quyết định và khi nào. Khi debug một bản nháp đã lưu, bắt đầu từ report ID, sau đó lấy run ID trong response để tìm trace.

```bash
rg 'report_run=<generation_run_id>' logs/ask.log
```

## 4. Thử một lượt trên máy local

Trong venv của repo, dùng `.env` đã có cấu hình PostgreSQL, embedding và OpenAI. Nếu đây là lần đầu chạy W6, tạo danh tính demo và áp dụng schema đã có trong code.

```bash
docker compose up -d db
python -m app.report_auth
python app/rag/init_db.py
```

Sau đó mở ba terminal tại thư mục gốc repo với cùng venv.

```bash
# Terminal 1
uvicorn app.mock_jira:app --port 8001

# Terminal 2
uvicorn app.main:app --env-file .env --port 8000

# Terminal 3
streamlit run app/ui/streamlit_app.py
```

1. Mở [Streamlit](http://127.0.0.1:8501/), chọn **Weekly Report → Member → BETA → Create a draft**. Dùng **Sprint 12**, `2026-11-16` đến `2026-11-20`. Nháp mẫu có **10 issue, 4 quá hạn, 2 blocker**.
2. Mở trích dẫn `PM-04:0` để thấy rủi ro vendor webhook. Mở `BETA-103` để kiểm tra blocker trong Jira, rồi bấm **Submit for review**.
3. Chuyển sang **PM** cùng project, mở **Pending review**, đối chiếu phiên bản và nguồn, ghi nhận xét rồi bấm **Approve**. Sau đó bấm **Send approved report (simulation)**.
4. Mở **Review history** để kiểm tra `submitted → approved → sent`. Thử sửa nội dung sau duyệt và quan sát bản mới về `draft`.

Có thể thử riêng bước sinh bản nháp bằng Swagger ở [Reports](http://127.0.0.1:8000/docs#/Reports). **Mọi** route `/reports/*` cần **Bearer demo** (`python -m app.report_auth` tạo `W6_REPORT_DEMO_SECRET`). `project_id` trong body phải khớp project trong token. Header `X-Allowed-Project` chỉ còn cho `/ask` và `/search`, không thay bearer báo cáo. [Hướng dẫn setup](../../README.md#w6-report-drafts)

## 5. Đọc kết quả eval

Chạy `python scripts/evaluate_w6.py` để kiểm tra workflow và các nhánh lỗi trên schema PostgreSQL tạm. Runner đọc dữ liệu RAG giả lập đã index và gọi Jira mock. Bản chạy đã lưu đạt **10/10 ca workflow**, **3/3 ca lỗi**, và khoảng **4,6–9,4 giây** cho các ca sinh nháp thông thường được đo.

Khi review, có thể mở ca BETA để đối chiếu số liệu, ca ALPHA để kiểm tra hai mốc release khác nhau, và ca lỗi Jira để thấy lượt thử lại cùng kết quả chặn gửi. [Checklist W6](W6_CHECKLIST.md) · [Tổng kết eval](W6_EVAL.md) · [Kết quả theo ca](w6_eval.json) · [Trace](w6_eval_trace.log)
