# Checklist tuần 6 — Báo cáo tuần và PM duyệt

**F03 + F04 · Gate 3**

Mục tiêu là tạo bản nháp báo cáo tuần từ tài liệu dự án và Jira mock, cho PM kiểm tra nguồn, sửa nội dung và duyệt đúng phiên bản trước khi gửi hoặc cập nhật dữ liệu.

Nguồn yêu cầu là [slide V12](../../documents/TMA_AI_Engineering_Fast_Track_Member_Package_v12_Self_Learning_Ready.pptx), đặc biệt slide 32–33, cùng [hướng dẫn nộp W6](../../assignments/W06_START_HERE.md).

## Tiêu chí đạt

| Tiêu chí trong đề | Bằng chứng cần có khi review |
| --- | --- |
| Ít nhất **3 bước nghiệp vụ trong một lần chạy** | Trace cùng một run cho thấy lấy tài liệu, lấy dữ liệu Jira, tổng hợp bằng chứng và tạo nháp. |
| Ít nhất **9/10 ca workflow** đạt | Báo cáo eval ghi kết quả từng ca, dữ kiện mong đợi và kết quả kiểm tra. |
| **100%** hành động gửi/cập nhật dữ liệu phải qua duyệt | Test cho thấy server chỉ cho gửi phiên bản đã được PM có quyền phê duyệt. |
| **3/3** tình huống lỗi được bơm vào xử lý an toàn | Trace ghi bước lỗi, cách ứng xử và trạng thái cuối. |
| Mục tiêu MVP là tạo nháp trong **≤ 2 phút** trên dữ liệu mẫu | Ghi thời gian tạo nháp trong demo hoặc eval. |

## Hiện trạng trên w6

- [x] Có [RAG theo dự án](../../app/rag/retriever.py), [Jira mock chỉ đọc](../../app/agent/tools.py) và [logic Python tính overdue/blocker](../../app/agent/analyze.py) từ W3–W5.
- [x] Có [incremental ingest](../../app/rag/ingest.py) và [trang Documents](../../app/ui/components/documents.py) để sửa trực tiếp, cập nhật index và kiểm tra các chunk.
- [x] Dữ liệu thử mâu thuẫn nằm trong ca W6-05. Eval tạo chỉ mục riêng từ dữ liệu hiện tại cho các ca báo cáo thông thường.
- [x] Có bảng `reports` và API lưu, đọc lại bản nháp mẫu. Đã kiểm tra thật ALPHA · Sprint 12 bằng `POST /reports` (201) và `GET /reports/{report_id}` (200) với trạng thái `draft`. Đọc cùng ID từ BETA nhận 404.
- [x] API bản nháp lưu và đọc lại `evidence` của tài liệu hoặc issue Jira, cùng `updated_at`. Đã kiểm tra bản nháp cũ giữ nguyên ID và nhận `evidence = []`, `updated_at = created_at`.
- [x] `POST /reports/generate` nối RAG và Jira, tính số liệu sprint, tạo bản nháp có nguồn và lưu lại. Demo BETA · Sprint 12 trả HTTP 201 trong khoảng 9 giây, đọc lại HTTP 200, có 4 issue quá hạn và 2 blocker.
- [x] Có tab **Weekly Report** và luồng gửi duyệt, duyệt/từ chối, sửa phiên bản và gửi mô phỏng. Đã kiểm tra UI cùng FastAPI và PostgreSQL trên schema thử riêng.
- [x] Chạy đủ 10 ca workflow và 3 ca lỗi. Kết quả và trace nằm trong [báo cáo eval W6](W6_EVAL.md).

## Sơ đồ workflow chi tiết

Đây là thiết kế đề xuất cho W6. Trang **Documents** vẫn là nơi cập nhật tài liệu vào pgvector. Khi tạo báo cáo, workflow dùng index đã có và đọc Jira theo sprint đã chọn.

### F03 — Tạo bản nháp

```mermaid
flowchart TD
    A["Người dùng chọn project, sprint, kỳ báo cáo"] --> B["FastAPI tạo run ID và kiểm tra quyền project"]
    B --> C{"Có quyền?"}
    C -->|Không| D["Từ chối yêu cầu và dừng trước khi lấy dữ liệu"]
    C -->|Có| E["RAG lấy chunk từ pgvector trong project"]
    C -->|Có| F["Đọc issue từ Jira mock theo project và sprint"]
    E --> G{"Kết quả lấy dữ liệu"}
    F --> G
    G -->|Hai nguồn phản hồi| H["Tổng hợp đoạn trích và issue hợp lệ"]
    G -->|Một nguồn lỗi sau retry| I["Dùng nguồn còn lại và ghi rõ nguồn bị thiếu"]
    G -->|Cả hai nguồn lỗi| J["Trả lỗi, ghi trace, dừng tạo bản nháp"]
    H --> K["Python tính số liệu sprint theo ngày chốt"]
    I --> K
    K --> L["LLM soạn báo cáo theo schema và gắn nguồn"]
    L --> M{"Schema và mã nguồn hợp lệ?"}
    M -->|Có| N["Lưu bản nháp vN, bằng chứng và trạng thái đủ dữ liệu"]
    M -->|Không| O["Thử lại có giới hạn, ghi lỗi nếu vẫn sai"]
    O -->|Thử lại| L
    N --> P["Streamlit mở bản nháp, nguồn và phần thông tin còn thiếu"]
```

- **RAG** trả đoạn nguyên văn cùng `doc_id` và `chunk_index`. **Jira** trả issue, trạng thái, hạn và blocker. Python chỉ tính các chỉ số Jira khi đã lấy được nguồn Jira. Khi Jira lỗi, ô số liệu hiển thị **chưa có dữ liệu**.
- Python đóng gói bằng chứng trước khi gọi LLM. Nội dung lấy từ tài liệu và Jira là dữ liệu đầu vào. Các quyết định về quyền, trạng thái và điều kiện gửi nằm ở FastAPI.
- Dữ kiện trong báo cáo trỏ vào bản chụp bằng chứng được lưu với bản nháp. Ví dụ, trích dẫn `REQ-01 / chunk 0` trên báo cáo v1 vẫn mở đúng đoạn nguồn mà v1 đã dùng sau khi tài liệu được ingest lại.

### F04 — PM xem, duyệt và gửi

```mermaid
flowchart TD
    A["Bản nháp vN"] --> B["Người dùng chỉnh nội dung và gửi duyệt"]
    B --> C["FastAPI lưu phiên bản vN và chuyển sang awaiting_review"]
    C --> D["PM mở đúng phiên bản, xem nguồn và nhận xét"]
    D --> E{"Server xác nhận vai trò PM và quyền project?"}
    E -->|Không| F["Từ chối thao tác duyệt"]
    E -->|Có| G{"Quyết định của PM"}
    G -->|Từ chối| H["Lưu rejected và lý do"]
    G -->|Duyệt| I["Lưu approved, reviewer ID, thời điểm và phiên bản"]
    H -->|Sửa lại| J["Tạo vN+1 ở trạng thái draft"]
    I -->|Sửa nội dung| J
    J --> B
    I -->|Yêu cầu gửi| K{"Đúng project, đúng phiên bản hiện hành, đã duyệt và đủ bằng chứng?"}
    K -->|Không| L["Chặn gửi và ghi lý do"]
    K -->|Có| M["Tạo hoặc trả lại bản ghi gửi mô phỏng cho vN"]
    M --> N["Hiển thị trạng thái đã gửi và lưu audit log"]
```

- Server kiểm tra trạng thái `awaiting_review` và phiên bản hiện hành trước khi ghi quyết định của PM. Nếu có bản sửa mới trong lúc PM đang xem, yêu cầu mở lại đúng phiên bản.
- API gửi kiểm tra lại điều kiện mỗi lần được gọi, kể cả khi người dùng gọi trực tiếp từ Swagger. Một ràng buộc duy nhất theo `report_id + version` giữ cho hai lần bấm gửi chỉ có một bản ghi gửi mô phỏng.
- **Trace** theo `run_id` giúp đối chiếu các bước lấy dữ liệu, tạo nháp và lỗi tool. **Audit log** theo `report_id + version` ghi ai gửi duyệt, ai quyết định và khi nào báo cáo được gửi.

### Ví dụ demo một lượt

Chọn **BETA · Sprint 12** theo [hướng dẫn demo](w6_walkthrough.md). Sau khi gửi v1, thêm một tiêu đề bản sửa và lưu v2. Bản v2 quay về **draft** và cần PM duyệt lại.

## 1. Tạo bản nháp báo cáo — F03

- [x] Chốt đầu vào gồm project, sprint và kỳ báo cáo. Dùng ngày chốt của kỳ báo cáo để tính overdue.
- [x] Kiểm tra project từ Bearer demo trước khi lấy bằng chứng. Dùng retriever theo project và Jira tool chỉ đọc.
- [x] Trong một lần chạy, lấy đoạn tài liệu, lấy issue Jira, tính số liệu bằng Python, rồi gọi model để tạo nháp có cấu trúc.
- [x] Báo cáo gồm **tiến độ, việc đã xong, blocker, rủi ro, hành động tiếp theo, dữ kiện còn thiếu hoặc chưa chắc**.
- [x] Gắn nguồn cho từng nhận định thực tế. Dùng `doc_id` và `chunk_index` cho tài liệu, dùng `issue_key` cho Jira. Server kiểm tra mã nguồn thuộc tập bằng chứng của lần chạy.
- [x] Khi nguồn mâu thuẫn, nêu điểm khác nhau và dẫn cả hai. Nếu Jira chỉ có trạng thái hiện tại, ghi “hiện đang Done” và đánh dấu thiếu ngày hoàn thành trong tuần.
- [x] Lưu bản nháp và bằng chứng đã dùng trong PostgreSQL để PM xem lại đúng dữ liệu của lần tạo báo cáo.

## 2. Xây luồng review và phê duyệt — F04

- [x] Lưu report ID, project, phiên bản, trạng thái, người tạo và thông tin người duyệt. Ghi audit log cho từng lần gửi duyệt, duyệt, từ chối và gửi báo cáo.
- [x] Triển khai chuyển trạng thái `draft → awaiting_review → approved | rejected` ở FastAPI. Kiểm tra vai trò PM và quyền theo project từ danh tính phía server.
- [x] Cho sửa bản nháp và yêu cầu duyệt lại khi nội dung thay đổi. Phê duyệt gắn với đúng phiên bản.
- [x] Kiểm tra nguồn và dữ kiện có cấu trúc của dòng sửa, giữ số liệu sprint do server tính. PM xem thay đổi và đối chiếu phần diễn giải với nguồn.
- [x] Kiểm tra quyền và trạng thái tại điểm thực hiện hành động gửi/cập nhật. Chặn thao tác trên phiên bản chưa duyệt, đã bị từ chối hoặc thuộc project khác.
- [x] Dùng thao tác **gửi mô phỏng** cho demo. Lưu bản ghi gửi một lần cho mỗi phiên bản để lần bấm lại cho cùng kết quả. Jira mock tiếp tục chỉ đọc.
- [x] Thêm màn hình **Weekly report** trong Streamlit. Người dùng tạo và sửa nháp, mở nguồn, gửi duyệt. PM xem nội dung, duyệt hoặc từ chối và xem trạng thái gửi.

## 3. Xử lý lỗi và lưu trace

- [x] Đặt timeout và giới hạn retry cho lỗi tạm thời. Ghi trace theo run ID, tên bước hoặc tool, thời gian chạy, kết quả và mã lỗi.
- [x] Nếu thiếu một nguồn, thông báo phần dữ kiện còn thiếu và chặn gửi báo cáo khi bằng chứng cần thiết chưa đủ.
- [x] Nếu model vẫn trả dữ kiện không hợp lệ sau khi thử lại, giữ trace và trả lỗi khi cả hai nguồn đã có. Khi một nguồn bị mất, lưu nháp từ dữ liệu còn lại, hiển thị cảnh báo và chặn gửi.
- [x] Đã kiểm tra API chặn đọc lịch sử chéo dự án, duyệt bằng tài khoản thành viên, gửi trước duyệt và gửi khi thiếu bằng chứng. Đã chạy hai lượt gửi đồng thời để kiểm tra không tạo thêm sự kiện gửi.

## 4. Chạy eval Gate 3

Tạo bộ ca W6 riêng trên dữ liệu giả lập. Mỗi ca đạt khi dữ kiện và nguồn đúng, trạng thái cuối đúng và bản ghi gửi khớp kỳ vọng.

| Ca | Kịch bản đề xuất | Kỳ vọng chính |
| --- | --- | --- |
| 01 | Báo cáo ALPHA | Có nháp, có nguồn tài liệu và issue ALPHA. |
| 02 | Báo cáo BETA | Đúng số liệu sprint và blocker từ Jira. |
| 03 | Báo cáo GAMMA | Dữ kiện và nguồn thuộc GAMMA. |
| 04 | Thiếu dữ kiện | Nêu rõ phần thiếu hoặc chưa chắc. |
| 05 | Hai nguồn mâu thuẫn | Nêu điểm mâu thuẫn và dẫn hai nguồn. |
| 06 | PM duyệt rồi gửi hai lần | Phiên bản được duyệt tạo đúng một bản ghi gửi. |
| 07 | PM từ chối | Trạng thái là `rejected`, thao tác gửi bị chặn. |
| 08 | Sửa phiên bản đã duyệt | Phiên bản mới cần duyệt lại. |
| 09 | Gửi trước duyệt | API chặn gửi và giữ nguyên số bản ghi gửi. |
| 10 | Người dùng từ project khác truy cập | API chặn đọc, sửa và duyệt báo cáo. |

Ba tình huống lỗi bơm vào để kiểm tra riêng:

- [x] Jira timeout sau khi đã lấy được tài liệu. Trace ghi timeout, báo cáo hiển thị Jira đang thiếu và thao tác gửi bị chặn.
- [x] RAG lỗi kết nối, nguồn Jira vẫn lấy được. Trace ghi lỗi nguồn, báo cáo hiển thị phần tài liệu đang thiếu và thao tác gửi bị chặn.
- [x] Model trả sai schema hoặc nguồn không hợp lệ. Server thử lại có giới hạn, ghi lỗi và trả trạng thái an toàn nếu vẫn thất bại.

## 5. Chuẩn bị demo và nộp bài

- [x] Có [sơ đồ workflow đề xuất](#sơ-đồ-workflow-chi-tiết) cho luồng tạo nháp, xử lý lỗi, PM duyệt và gửi mô phỏng.
- [x] Viết [lệnh chạy và kịch bản demo đầy đủ](w6_walkthrough.md).
- [ ] Quay demo để đính kèm vào PR.
- [x] Lưu kết quả **10 ca workflow**, **3 ca lỗi**, trace mẫu và thời gian tạo nháp.
- [x] Soạn [mô tả PR theo mẫu tuần](w6_pr_description.md).
- [ ] Điền link demo và PR khi nộp.

**Thứ tự đề xuất** · Làm một luồng BETA từ tạo nháp đến duyệt/gửi qua API trước. Sau đó nối Streamlit, hoàn thiện xử lý lỗi và chạy đủ eval.
