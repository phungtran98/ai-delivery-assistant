# Kết quả eval W6 — Gate 3

Lần chạy local lúc **2026-12-18T16:55:46.475243+00:00**. Runner gọi FastAPI, dùng RAG trên ngữ liệu giả lập đã index, Jira mock và model đã cấu hình. Runner tạo một schema PostgreSQL tạm cho báo cáo và lịch sử duyệt, sau đó dọn schema này.

| Tiêu chí | Kết quả |
| --- | --- |
| Workflow | **10/10** đạt. Ngưỡng yêu cầu là 9/10. |
| Lỗi chủ động | **3/3** đạt. |
| Quyền PM, phiên bản duyệt và phạm vi dự án | Các ca kiểm tra đều đạt. Hai yêu cầu gửi cùng phiên bản trả về cùng một sự kiện gửi. |
| Thời gian sinh bản nháp | **4.6–9.4 giây** trong bốn ca sinh báo cáo có dữ liệu hoàn chỉnh hoặc sprint rỗng. |

## Ca minh họa

- **BETA · Sprint 12.** Báo cáo có 10 issue, 4 quá hạn và 2 blocker tại ngày chốt. Bản chụp các issue khớp với fixture Jira. Kết quả đọc lại giữ nguyên nội dung và nguồn.
- **Nguồn ALPHA mâu thuẫn.** Báo cáo nêu 10/12/2026 từ `REQ-01` và 03/12/2026 từ một tài liệu ALPHA khác, kèm trích dẫn cho cả hai.
- **Thiếu nguồn.** Jira timeout hoặc RAG mất kết nối đều được thử lại hai lần, lưu bản nháp với cảnh báo và chặn gửi dù phiên bản đã được PM duyệt.
- **Nguồn do model trả sai.** Server từ chối sau hai lần thử và số báo cáo trong DB giữ nguyên.

## Review giao diện PM

- Chọn vai **PM** để mở danh sách **Pending review**. Bộ lọc **All reports** cho phép xem các báo cáo đã quyết định.
- Màn hình đưa trạng thái, số phiên bản, chỉ số sprint và thao tác review lên trước nội dung dài. Hai báo cáo cùng sprint và kỳ vẫn có mã nhận diện riêng.
- Trích dẫn như `PM-04:0` mở đúng đoạn đã lưu trong nhóm Documents. Trích dẫn issue mở đúng thẻ trong nhóm Jira.
- Test Streamlit xác nhận chọn đúng báo cáo chờ duyệt, gửi quyết định cho đúng phiên bản và giữ đúng báo cáo đang mở sau khi duyệt.

## Chạy lại

```bash
python scripts/evaluate_w6.py
pytest -q tests/test_w6_weekly_report_ui.py tests/test_w6_report_generation.py tests/test_w6_report_review.py tests/test_w6_reports.py
```

Dữ liệu theo ca, run ID và thời gian thực thi nằm trong [w6_eval.json](w6_eval.json). Log các bước và lần thử lại nằm trong [w6_eval_trace.log](w6_eval_trace.log).
