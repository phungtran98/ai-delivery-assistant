# Mentor code review — W6 Weekly Report và PM Approval

**Phạm vi.** Nhánh `w6` tại commit `2533534`, so với `w5` tại `98892ac`. Đánh giá F03/F04 theo slide 32–33 của V12 và theo mức cần thiết cho một bài tập backend có LLM, PostgreSQL và Jira mock chỉ đọc. Hành động gửi trong W6 là mô phỏng. [Đề gốc V12](../../documents/TMA_AI_Engineering_Fast_Track_Member_Package_v12_Self_Learning_Ready.pptx) · [Hướng dẫn W6](../../assignments/W06_START_HERE.md)

**Kết luận mentor (bản gốc @ `2533534`).** Workflow demo chạy được và backend đã thực thi duyệt theo phiên bản. **Đề nghị sửa rồi review lại trước khi chốt Gate 3** vì quyền dự án chưa được thực thi nhất quán trên mọi API báo cáo và bằng chứng có thể được lưu tại đường tạo nháp mà chưa xác minh xuất xứ.

**Trạng thái sau chỉnh (nhánh `w6` hiện tại).**

| Phát hiện | Trạng thái |
| --- | --- |
| **1 · F04 bearer toàn API** | **Đã sửa** — `POST/GET /reports`, `/generate`, `/regenerate` dùng `require_report_actor`; test 401 (header-only), 403 cross-project. |
| **2 · F03 nháp thủ công** | **Đã sửa** — `send` yêu cầu `generation_run_id` (chỉ bản sinh/regenerate); `POST /reports` vẫn lưu draft; lỗi `report_sources_unverified`. |
| **3 · citation đúng mã sai nội dung** | **Giữ PM review** — chưa thêm validator ngày/release tự động (P2). |
| **4 · `.env.example`** | **Đã bổ sung** `OPENAI_BASE_URL`, `EMBEDDING_MODEL`, `W6_MODEL`, `W6_REPORT_DEMO_SECRET`. |
| **5 · test ranh giới** | **Một phần** — thêm test auth/send; eval W6-10 giữ nguyên. |
| **6 · ingest vs file** | **Chưa làm** (P2 bổ trợ). |

**Demo (HTML + live).** Trang verdict/target/test một cột: [w6_mentor_demo_page.html](w6_mentor_demo_page.html) · [Preview trên GitHub (w6)](https://htmlpreview.github.io/?https://raw.githubusercontent.com/phungtran98/ai-delivery-assistant/w6/evidence/w6/w6_mentor_demo_page.html). Kịch bản bấm: [W6_DEMO_MENTOR.md](W6_DEMO_MENTOR.md).

## Đánh giá theo tiêu chí bài tập

| Tiêu chí | Đánh giá | Căn cứ |
| --- | --- | --- |
| **Logic workflow, ≥3 bước trong một run** | **Đạt** | Trace có `rag → jira → compile_evidence → draft → save_draft`. Python tính chỉ số sprint từ Jira, dùng ngày chốt làm mốc overdue. |
| **F03 · Báo cáo đúng dữ kiện, có nguồn** | **Đạt một phần** | Có Pydantic, snapshot và kiểm tra mã nguồn. Đường tạo thủ công chưa kiểm tra xuất xứ. Nhận định có mã nguồn hợp lệ vẫn có thể diễn giải sai. Xem phát hiện 2–3. |
| **F04 · PM duyệt trước khi gửi** | **Đạt trong workflow mô phỏng đã test** | Backend yêu cầu vai PM khi duyệt, kiểm tra phiên bản hiện hành trước khi gửi và lưu sự kiện gửi một lần. Sửa nội dung tạo phiên bản mới cần duyệt lại. |
| **F04 · Cách ly dữ liệu dự án** | **Chưa đạt đầy đủ** | List, history, edit và actions dùng bearer demo. Create, generate và read-by-ID vẫn lấy phạm vi từ header client tự khai. Xem phát hiện 1. |
| **Xử lý lỗi và trace · 3/3 lỗi bơm vào** | **Đạt theo bộ ca đã lưu** | Có retry có giới hạn, nháp một phần và kiểm tra chặn gửi khi một nguồn lỗi. Setup mới và lỗi commit ingest vẫn cần xử lý rõ hơn. Xem phát hiện 4 và 6. |
| **Kiểm thử · ≥9/10 workflow** | **Đạt theo bộ ca đã lưu** | Eval ghi **10/10 workflow**, **3/3 lỗi**, khoảng **4,6–9,4 giây** cho bốn ca sinh nháp được đo. Phạm vi bộ ca chưa đủ để chốt cách ly dự án trên toàn bộ API. Xem phát hiện 5. |
| **Tái lập và bàn giao** | **Cần bổ sung** | Có sơ đồ, hướng dẫn chạy và trace. Cấu hình mẫu còn thiếu biến bắt buộc. Checklist trong repo vẫn để mở việc trình diễn luồng demo đầy đủ và hoàn tất PR theo mẫu. |

[Kết quả eval](W6_EVAL.md) · [Trace mẫu](w6_eval_trace.log) · [Checklist nộp bài](W6_CHECKLIST.md#5-chuẩn-bị-demo-và-nộp-bài) · [Mẫu PR](../weekly_pr_template.md)

## Phát hiện và hướng sửa

### 1. [P1 · F04] Quyền dự án chưa được kiểm tra theo cùng một danh tính trên toàn bộ API báo cáo

**Quan sát.** `POST /reports`, `POST /reports/generate` và `GET /reports/{report_id}` dùng `X-Allowed-Project` từ client làm phạm vi. Các route list, history, edit và actions xác minh bearer demo rồi mới lấy project và vai trò. Kiểm tra project trong câu SQL chỉ giới hạn dữ liệu theo project đã được truyền vào, nên hiệu lực của nó phụ thuộc vào cách xác định project ở lớp API. [Header guard](../../app/main.py#L41) · [Create, generate và get](../../app/main.py#L216) · [Review router](../../app/report_review_api.py#L13)

**Sửa vừa sức W6.** Dùng chung dependency `require_report_actor` cho toàn bộ route báo cáo. Với create/generate, kiểm tra project trong body khớp `actor.project_id` trước khi đọc nguồn hoặc lưu dữ liệu. Với read-by-ID, truy vấn theo ID và project của actor. Giữ lựa chọn tài khoản demo trong môi trường local. Khi mở cho nhiều người dùng ở W7, gắn vai trò và project với tài khoản xác thực, đồng thời khóa hoặc giới hạn tab **Documents** vào vai trò có quyền quản trị corpus. [Tab Documents](../../app/ui/components/documents.py#L20)

**Điều kiện đóng.** Bổ sung bảng test cho tạo, sinh, đọc, lịch sử, sửa và actions với danh tính hợp lệ, thiếu danh tính và ngoài phạm vi project. Ca bị từ chối không gọi RAG/Jira/model và không ghi DB khi thao tác yêu cầu những bước đó.

### 2. [P1 · F03] Điều kiện gửi chưa xác minh bằng chứng thuộc đúng project và lần thu thập

**Quan sát.** Draft sinh tự động kiểm tra scope RAG/Jira trước khi chụp bằng chứng. `POST /reports` lưu `sources` và `evidence` do client cung cấp sau khi kiểm tra schema. Nhánh này gọi `save_draft` với `missing_sources` mặc định rỗng. Khi gửi, server kiểm tra `approved`, danh sách nguồn thiếu và evidence có phần tử. Các điều kiện này chưa chứng minh bằng chứng được thu thập và kiểm tra theo project/sprint của báo cáo. [Schema nháp](../../app/schemas.py#L88) · [Lưu nháp](../../app/reports.py#L39) · [Điều kiện gửi](../../app/reports.py#L150)

**Sửa vừa sức W6.** Vẫn cho lưu nháp thủ công. Đánh dấu bằng chứng của bản thủ công là chưa xác minh. Chỉ backend gắn trạng thái nguồn đã xác minh sau khi tự lấy dữ liệu hoặc đối chiếu mã ref với tài liệu và Jira trong đúng phạm vi. Khi gửi, dựa trên trạng thái kiểm chứng đã lưu theo phiên bản. Ghi riêng trường hợp Jira trả danh sách rỗng thành công để phân biệt với Jira không truy cập được.

**Điều kiện đóng.** Bản thủ công chưa được xác minh có thể lưu nhưng không được gửi. Bản sinh đủ nguồn, qua PM duyệt thì gửi được. Bản còn thiếu RAG hoặc Jira tiếp tục bị chặn dù đã duyệt.

### 3. [P2 · F03] Trích dẫn hợp lệ về mã nhưng có thể sai nội dung

**Quan sát.** Workflow đối chiếu `refs` với những mã có trong tập evidence rồi render `claim.text`. `PATCH` cho sửa toàn bộ văn bản và tạo phiên bản mới nhưng giữ snapshot nguồn từ bản trước. Đã kiểm tra bằng model giả lập cục bộ. Nhận định ghi một ngày release khác với ngày nằm trong đoạn nguồn vẫn đến bước lưu nháp khi mã ref khớp. Hiện PM là bước kiểm tra nội dung này. [Kiểm tra ref và render](../../app/report_workflow.py#L135) · [Tạo phiên bản sau sửa](../../app/reports.py#L123)

**Sửa vừa sức W6.** Giữ review của PM. Với nhận định kiểm tra được bằng dữ liệu cấu trúc, để Python dựng hoặc kiểm tra trước khi tiếp tục, ưu tiên issue key, status, due date và số liệu sprint. Với văn bản được sửa, kiểm tra các mã ref có trong snapshot và đánh dấu nhận định mới cần PM đối chiếu. Với ngày release hay rủi ro lấy từ văn bản, thêm một vài ca mẫu có dữ kiện mong đợi và yêu cầu PM mở đoạn trích khi duyệt.

**Điều kiện đóng.** Có ca ref hợp lệ nhưng sai dữ kiện. Chứng minh kết quả hoặc bị từ chối theo quy tắc có thể kiểm tra, hoặc được chỉ rõ để PM xác minh trước khi duyệt. Bản sửa vẫn giữ đúng snapshot của bản cũ trong lịch sử.

### 4. [P2 · Tái lập và xử lý lỗi] Cấu hình mẫu thiếu biến cần để chạy W6 từ đầu

**Quan sát.** `.env.example` thiếu `OPENAI_BASE_URL` và `EMBEDDING_MODEL`. RAG và ingest đọc cả hai, còn model báo cáo đọc `OPENAI_BASE_URL`. Xác minh cục bộ bằng cấu hình tối thiểu cho thấy thiếu base URL được báo thành lỗi `upstream` ngay trước khi có cuộc gọi model. Người chấm có thể mất thời gian kiểm tra kết nối thay vì bổ sung cấu hình. [Mẫu env](../../.env.example) · [Cấu hình RAG](../../app/rag/retriever.py#L28) · [Cấu hình model báo cáo](../../app/services/llm.py#L199)

**Sửa vừa sức W6.** Bổ sung các biến bắt buộc và placeholder hợp lệ vào mẫu env. Ghi rõ biến tùy chọn, kể cả `W6_MODEL` và bước tạo khóa demo. Kiểm tra cấu hình trước khi chạy ingest hoặc sinh báo cáo. Báo lỗi cấu hình bằng mã riêng, ghi tên biến thiếu và không ghi giá trị khóa hoặc token.

**Điều kiện đóng.** Từ checkout mới, mentor có thể làm theo README, cấp cấu hình model được phê duyệt, chạy init DB và ingest, sau đó tạo nháp qua UI. Thiếu biến cấu hình cho thông báo sửa được ngay.

### 5. [P2 · Kiểm thử] Eval xác nhận các ca hiện có nhưng chưa chứng minh các ranh giới quyền độc lập

**Quan sát.** Helper eval gửi bearer và header với cùng project. Ca W6-10 thay đổi chúng cùng nhau, nên kết quả 404 không phân biệt API đang dựa vào danh tính xác minh hay giá trị do client gửi. Ca W6-06 gửi lặp tuần tự. ERR-03 bơm một đối tượng đã đúng schema với ref lạ, nên kiểm chứng lọc ref, còn nhánh parse JSON/schema thực tế cần ca riêng. [Helper và auth header](../../scripts/evaluate_w6.py#L41) · [W6-06](../../scripts/evaluate_w6.py#L117) · [W6-10](../../scripts/evaluate_w6.py#L154) · [ERR-03](../../scripts/evaluate_w6.py#L187)

**Sửa vừa sức W6.** Bổ sung các ca phủ kiểm tra quyền ở phát hiện 1. Giữ một ca gửi lặp và thêm kiểm thử gửi đồng thời trên PostgreSQL để xác nhận một event cho mỗi phiên bản. Dùng dữ liệu trả về giả lập để kiểm tra lỗi JSON/schema tại lớp gọi model. Khi test các nhánh bị chặn, kiểm tra mã lỗi và trạng thái hoặc event cuối, gồm trường hợp DB không thay đổi.

**Điều kiện đóng.** Test mới đi qua entry point thực của API, và kết quả nêu rõ đang chứng minh kiểm tra quyền, validation, retry hay idempotency. Giữ nguyên bộ ca gốc và báo cáo lại kết quả sau khi sửa.

### 6. [P2 · Tính nhất quán] Tab Documents có thể lưu file mới trong khi index còn bản cũ

**Quan sát.** Incremental ingest thay file nguồn bên trong transaction cập nhật chunks. File đã đổi trước khi kết thúc context manager và xác nhận commit PostgreSQL. Nếu commit thất bại sau khi đổi file, DB có thể rollback còn file vẫn chứa bản mới. Đã xác minh thứ tự này bằng commit failure giả lập, với file và DB thay bằng đối tượng trong bộ nhớ. [Thứ tự persist của ingest](../../app/rag/ingest.py#L171)

**Sửa vừa sức W6.** Cho phép file là bản gốc và khai báo rõ trạng thái index. Lưu hoặc đối chiếu hash phiên bản file với hash bản index đã commit. Khi hai hash lệch, UI hiển thị tài liệu chưa sync và cho retry ingest an toàn. Trong lúc chưa sync, workflow đánh dấu thiếu hoặc cũ đối với nguồn đó để PM biết. Có thể giữ tab **Documents** làm công cụ local nếu chưa cần xử lý ngay trong luồng báo cáo chính.

**Điều kiện đóng.** Bơm lỗi commit sau khi file đã đổi. UI báo index chưa sync. Lần retry cập nhật index đúng bản file mà không ghi đè chỉnh sửa mới hơn. Đây là phần bổ trợ của bài, ưu tiên sau các vấn đề F03/F04 ở trên.

## Thứ tự nộp lại

1. **Sửa hai điểm P1** và bổ sung ca kiểm tra quyền theo actor, phạm vi evidence và chặn gửi bản thiếu nguồn.
2. **Củng cố F03 và khả năng chạy lại** bằng một ca ref đúng nhưng dữ kiện sai, một ca JSON lỗi và hướng dẫn setup kiểm chứng được từ cấu hình mẫu.
3. **Chạy lại bộ test và eval**, kèm report ID, version, event audit và run ID từ demo BETA. Trình diễn một bản được gửi sau duyệt và một bản bị chặn sau khi tạo phiên bản mới hoặc mất nguồn. Đính kèm evidence vào PR theo mẫu để AI Lead review.

## Giới hạn xác minh

- Lần rà soát này chạy **21/21 test đạt**, gồm bốn file `tests/test_w6_*.py` và `tests/test_mock_jira.py`. Ba kiểm tra bổ sung dùng stub cục bộ cho grounding, cấu hình và thứ tự commit ingest.
- Số **10/10**, **3/3** và thời gian sinh nháp lấy từ artifact của member ngày 18/12/2026. Lần review này dùng kết quả đã lưu cho eval có model và pgvector, cùng đọc code cho các phát hiện về biên phân quyền và xuất xứ nguồn.
