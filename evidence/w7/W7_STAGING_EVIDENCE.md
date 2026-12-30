# W7 — Bằng chứng chạy trên staging

Lượt chạy lúc **22:05 ngày 30/12/2026** trên staging Singapore, release **c2b625d**, ECS task definition **delivery-w7-fargate-api:5**. [Mở staging](https://ai-delivery-asistant.tigerz2h.click/) · [Pipeline 52718225628](https://github.com/phungtran98/ai-delivery-assistant/actions/runs/52718225628)

## Báo cáo mẫu và các bước đã chạy

Dùng dự án **ALPHA**, Sprint **12**, kỳ **28/12/2026–01/01/2027**. Bản v1 có 15 mục bằng chứng, gồm tài liệu và issue Jira. Gửi mô phỏng chỉ ghi sự kiện trong ứng dụng.

- **Report ID** 8709778b-78a4-43ca-9cf3-5590453dc637
- **Generation run ID** 30837adf-feac-4725-9ef5-705d08c5cff7

| Thao tác | Vai trò | HTTP | Thời gian API | Trạng thái | X-Request-ID |
| --- | --- | ---: | ---: | --- | --- |
| Tạo nháp | Member | 201 | 13.885,4 ms | Draft | f8cc1c9bf86a43b5a62adec4d66355a8 |
| Gửi duyệt | Member | 200 | 92,7 ms | Awaiting review | 5d3b3435dd5b450aa692fbdf64bfa6ef |
| Duyệt | Pm | 200 | 80,1 ms | Approved | afb50d94e4b246c5822ae28b5e80d755 |
| Gửi mô phỏng | Pm | 200 | 80,0 ms | Sent (simulation) | adea5d6158874ebe937ac94225c0a622 |

## Đối chiếu CloudWatch

Các dòng dưới đây lấy từ log group **/ecs/delivery-w7-fargate**, stream API. Request tạo nháp nối với generation run ID qua sự kiện report_run.

| Sự kiện | Kết quả ghi nhận |
| --- | --- |
| Embedding truy vấn | 34 token đầu vào |
| Jira get_sprint_issues | HTTP 200, lần thử 1, 3.098,6 ms |
| Sinh bản nháp | 1714 token đầu vào, 935 token đầu ra, tổng 2649 token |
| Lưu bản nháp | RAG, Jira, sinh bản nháp và lưu DB ghi outcome ok |
| Chi phí model | CloudWatch ghi estimated_cost_usd = null cho embedding và bản nháp. Task chưa có đơn giá model. |

Mở CloudWatch Logs Insights tại Singapore, chọn log group trên và chọn khung giờ bao quanh lượt chạy. Có thể tìm bằng request ID hoặc generation run ID. Log group giữ bảy ngày theo cấu hình staging.

```text
fields @timestamp, @logStream, @message
| filter @message like /f8cc1c9bf86a43b5a62adec4d66355a8/
    or @message like /30837adf-feac-4725-9ef5-705d08c5cff7/
| sort @timestamp asc
```

## Bằng chứng kiểm thử liên quan

- [Run và artifact w7-security-results](https://github.com/phungtran98/ai-delivery-assistant/actions/runs/52718225628) ghi 10/10 ca security đạt.
- [Checklist W7](W7_CHECKLIST.md) ghi phạm vi regression offline và các điểm xác thực còn mở.
