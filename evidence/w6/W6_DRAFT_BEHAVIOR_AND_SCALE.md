# Mentor walkthrough — Tạo report draft khi dữ liệu tăng

Phạm vi rà soát là nhánh `w6` tại `3a77146`. Repo có 15 tài liệu giả lập trong manifest và 30 issue Jira mock. Phép đo bên dưới tăng số issue trong một sprint và giữ cố định 5 đoạn RAG.

## Một lần bấm Generate draft

```
Streamlit → FastAPI → pgvector → Jira mock → Python gom evidence
          → LLM soạn nháp → backend kiểm tra → PostgreSQL → HTTP 201
```

| Bước | Dữ liệu vào và hành vi hiện tại |
| --- | --- |
| **Request** | UI gửi `project_id`, `sprint_id`, `period_start`, `period_end` tới `POST /reports/generate`. Server kiểm tra định dạng và kỳ báo cáo rồi đối chiếu project với actor từ bearer demo. Sau đó cấp `generation_run_id`. |
| **RAG** | Tạo embedding cho một câu truy vấn gồm project, hai ngày và các chủ đề tiến độ, mốc bàn giao, rủi ro. pgvector tìm theo cosine distance, lọc `project_id` trong SQL và trả tối đa 5 chunk. Ngày nằm trong câu truy vấn ngữ nghĩa. SQL hiện chỉ lọc theo project. |
| **Jira** | Sau RAG, gọi `GET /projects/{project}/sprints/{sprint}/issues`. Mock trả cả danh sách trong một lần gọi. Workflow kiểm tra project/sprint của kết quả, rồi giữ issue key, status, due date và blocker. |
| **Tính chỉ số** | Python tính trên toàn bộ issue đã lấy. Overdue có hạn nhỏ hơn `period_end` và chưa Done. Blocker dựa vào trường blocker có nội dung. Jira mock chỉ có trạng thái hiện tại, nên thiếu dữ liệu để xác nhận thời điểm issue chuyển sang Done. |
| **LLM và kiểm tra** | JSON gửi model gồm scope, nguồn thiếu, tối đa 5 chunk và toàn bộ issue đã chuẩn hóa. Model viết nháp. Backend kiểm tra schema, mã trích dẫn và một số dữ kiện có cấu trúc như ngày ISO, issue key và trạng thái. PM vẫn phải đối chiếu ý nghĩa của nhận định với nguồn. |
| **Lưu** | PostgreSQL lưu bản hiện hành, snapshot v1 và event `created` trong một giao dịch. API trả 201 với report ID, run ID, phiên bản, trạng thái `draft` và evidence. |

[UI](../../app/ui/components/weekly_report.py#L125) · [API tạo draft](../../app/main.py#L227) · [Workflow](../../app/report_workflow.py#L118) · [SQL retrieval](../../app/rag/retriever.py#L60) · [Jira mock](../../app/mock_jira.py#L17) · [Kiểm tra dữ kiện](../../app/report_evidence.py#L19) · [Giao dịch lưu](../../app/reports.py#L47)

### Ca để mentor mở trực tiếp

Trong **Weekly Report → Member**, chọn **BETA · Sprint 12 · kỳ 16–20/11/2026**. Đối chiếu **10 issue, 2 đang Done, 4 quá hạn và 2 blocker**. Mở nguồn `PM-04:0` về webhook của nhà cung cấp và issue `BETA-103` để xem blocker. Trong ca W6-02 đã lưu, RAG tìm 5 đoạn, Jira trả 10 issue, bước model mất **7,05 giây** và toàn ca eval mất **7,65 giây**. Dùng `generation_run_id` để thấy các bước trong một run, sau đó dùng `report_id` để đọc lại nội dung đã lưu. [W6-02](w6_eval.json) · [Trace đã lưu](w6_eval_trace.log)

### Khi thiếu dữ liệu hoặc model lỗi

| Tình huống | Kết quả cần thấy |
| --- | --- |
| Jira trả danh sách rỗng, RAG còn tài liệu | Draft có **0 issue** và Jira được ghi nhận là nguồn đã trả thành công. |
| Jira timeout hoặc RAG lỗi kết nối, nguồn kia còn bằng chứng | Lỗi tạm thời có tối đa hai lượt gọi nguồn. Draft có cảnh báo `missing_sources` và server chặn gửi dù PM đã duyệt. Jira timeout thì số liệu Jira không có để hiển thị. |
| Một nguồn thiếu và model vẫn lỗi | Workflow lưu nháp dự phòng từ evidence còn lại, bỏ phần tóm tắt chưa kiểm chứng. Nếu Jira còn phản hồi thì vẫn có thể hiện số liệu Python đã tính. |
| Hết bằng chứng sử dụng được | API trả **503** và run ID. Dừng trước khi gọi model hoặc ghi draft. |
| Đủ nguồn nhưng model vẫn dẫn nguồn sai hoặc sai dữ kiện có cấu trúc sau retry | API trả **502 `bad_output`** và run ID. Không ghi draft. |
| Bấm tạo lại một báo cáo đã lưu khi lần đọc mới thiếu nguồn | API trả **503 `report_refresh_sources_incomplete`**. Giữ bản hiện hành. Nếu tạo lại thành công, cùng report ID có phiên bản mới ở `draft`. |

[Các test nhánh lỗi](../../tests/test_w6_report_generation.py) · [API tạo lại](../../app/main.py#L234) · [Điều kiện gửi](../../app/reports.py#L194)

## Khi dữ liệu lớn hơn

### Sprint nhiều issue

Đã gọi API tạo draft qua FastAPI TestClient và để workflow đọc endpoint Jira mock trong cùng tiến trình. Mức 10 issue dùng fixture BETA. Các mức lớn lặp mẫu status, hạn và blocker với issue key riêng. Retriever trả 5 chunk giả lập cố định. Model và bước lưu dùng stub trong bộ nhớ.

| Issue/sprint | Chunk RAG | JSON đầu vào model | Mục evidence chuyển vào bước lưu | Body API trả về |
| ---: | ---: | ---: | ---: | ---: |
| 10 | 5 | 2.086 B | 15 | 2.824 B |
| 100 | 5 | 12.364 B | 105 | 12.566 B |
| 1.000 | 5 | 115.346 B | 1.005 | 110.253 B |
| 10.000 | 5 | 1.161.348 B | 10.005 | 1.111.360 B |

Cả bốn ca trả 201 và số liệu Python khớp fixture. Với 10.000 issue, riêng text draft đã khoảng **110 KB** vì dòng tổng số dẫn tất cả issue key. Hệ thống chưa giới hạn kích thước JSON evidence đưa vào model. Cần đo riêng token, giới hạn model, độ trễ DB và thời gian đầu cuối với dependency thật. [Đóng gói và dựng báo cáo](../../app/report_workflow.py#L137) · [Cấu hình LLM](../../app/services/llm.py#L202)

API history tải nội dung và evidence của mọi phiên bản. UI cũng dựng một mục cho mỗi issue. Khi số issue và số lần sửa cùng tăng, cần kiểm tra kích thước phản hồi history và thời gian mở màn hình PM. [API history](../../app/reports.py#L104) · [UI evidence](../../app/ui/components/weekly_report.py#L233)

### Corpus nhiều tài liệu

RAG vẫn chỉ đưa tối đa 5 đoạn vào draft. Rủi ro chính khi corpus tăng là truy vấn mất nhiều thời gian hơn hoặc bỏ sót một mốc release, rủi ro hay quyết định quan trọng. Schema có index project và IVFFlat. Đo truy vấn trên corpus giả lập bằng `EXPLAIN (ANALYZE, BUFFERS)` và đo tỷ lệ tìm được các đoạn cần thiết theo project, cùng kích cỡ dữ liệu. Chỉ mục xấp xỉ dùng chung giữa nhiều project có thể ảnh hưởng đến độ bao phủ và tốc độ truy vấn. [Schema](../../app/rag/schema.sql#L28) · [pgvector về truy vấn có lọc](https://github.com/pgvector/pgvector#filtering)

## Phương án mở rộng vừa sức bài tập

1. **Tính đủ, gửi model có chọn lọc.** Với Jira phân trang, lấy đủ các trang trong đúng project/sprint để tính tổng. Chọn các blocker, issue quá hạn và thay đổi đáng chú ý theo quy tắc rõ ràng. Giới hạn evidence gửi model theo số mục hoặc token và hiển thị số issue còn lại. Giữ snapshot đầy đủ để PM đối chiếu.
2. **Đo chất lượng tìm nguồn.** Nếu eval cho thấy bỏ sót dữ kiện, thử truy vấn riêng cho tiến độ, mốc bàn giao và rủi ro. Gộp, loại trùng và giữ giới hạn tổng số đoạn. So sánh bộ câu có đoạn mong đợi trước và sau thay đổi.
3. **Tải chi tiết khi PM mở.** Trả metadata phiên bản trước, tải evidence theo phiên bản đang xem, phân trang issue và vẫn cho mở đúng nguồn từ citation. Ghi số trang Jira, số mục đưa vào model, token và thời gian từng bước theo run ID.
4. **Đo thời gian cả lần tạo.** Theo dõi p95 trên dữ liệu và số lượt chạy đại diện. Đặt ngân sách thời gian cho toàn request vì RAG, Jira và model hiện chạy tuần tự, có thể thử lại. Chỉ cân nhắc job nền nếu thời gian đo được vượt mức chờ phù hợp với UI.

**Câu kiểm tra member.** Nếu sprint có 10.000 issue nhưng chỉ đưa 30 issue ưu tiên vào model, tổng overdue tính từ đâu và PM xem một issue nằm ngoài 30 mục đó bằng cách nào? Đáp án cần chỉ được bước tính trên toàn bộ snapshot, cách chọn evidence, cảnh báo phạm vi tóm tắt và đường mở dữ liệu đầy đủ.

**Xác minh.** 27/27 test W6 và Jira mock đạt trong lần chạy này. Thời gian BETA lấy từ eval đã lưu ngày 21/12. Phép đo kích thước chạy ngày 23/12 với dependency giả lập kể trên.
