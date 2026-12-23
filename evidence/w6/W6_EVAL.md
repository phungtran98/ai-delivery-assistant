# Kết quả eval W6 — Gate 3

Lần chạy local lúc **21:23 ngày 21/12/2026 (UTC+7)**. Runner dựng lại chỉ mục từ tài liệu trong repo, gọi FastAPI với Jira mock và model đã cấu hình. Chỉ mục, báo cáo và lịch sử duyệt được lưu trong schema PostgreSQL tạm rồi dọn sau khi chạy.

| Tiêu chí | Kết quả |
| --- | --- |
| Workflow | **10/10** đạt. Ngưỡng yêu cầu là 9/10. |
| Nhiều bước trong một lần chạy | Trace có bước RAG, Jira, tổng hợp bằng chứng, sinh và lưu nháp. |
| Lỗi chủ động | **3/3** đạt. |
| Quyền PM, phiên bản duyệt và phạm vi dự án | Các ca kiểm tra đều đạt. Hai yêu cầu gửi cùng phiên bản trả về cùng một sự kiện gửi. |
| Thời gian sinh bản nháp | **4,8–9,4 giây** trong bốn ca sinh báo cáo có dữ liệu hoàn chỉnh hoặc sprint rỗng. |
| Trace theo ca | Có log cho cả **13/13** ca, gồm sửa, duyệt, từ chối và gửi. |

## Ca minh họa

- **BETA · Sprint 12.** Báo cáo có 10 issue, 4 quá hạn và 2 blocker tại ngày chốt. Bản chụp các issue khớp với fixture Jira. Kết quả đọc lại giữ nguyên nội dung và nguồn.
- **Nguồn ALPHA mâu thuẫn.** W6-05 cấp hai đoạn riêng tại biên retriever. Báo cáo nêu 10/12/2026 từ `REQ-01` và 03/12/2026 từ `PM-03`, kèm trích dẫn cho cả hai. Các ca thông thường vẫn dùng tài liệu hiện tại của repo.
- **Thiếu nguồn.** Jira timeout hoặc RAG mất kết nối đều được thử lại hai lần, lưu bản nháp với cảnh báo và chặn gửi dù phiên bản đã được PM duyệt.
- **Bản sửa.** W6-08 kiểm tra bản sửa thiếu bằng chứng bị từ chối và bản sửa hợp lệ tạo phiên bản mới cần duyệt lại.
- **Nguồn do model trả sai.** Server từ chối sau hai lần thử và số báo cáo trong DB giữ nguyên.

Test offline kiểm tra thêm trường hợp RAG mất kết nối và model vẫn trả dữ kiện sai. Server lưu nháp từ dữ liệu Jira còn lại cùng cảnh báo và bỏ phần tóm tắt sai.

## Review giao diện PM

- Chọn vai **PM** để mở danh sách **Pending review**. Bộ lọc **All reports** cho phép xem các báo cáo đã quyết định.
- Màn hình đưa trạng thái, số phiên bản, chỉ số sprint và thao tác review lên trước nội dung dài. Hai báo cáo cùng sprint và kỳ vẫn có mã nhận diện riêng.
- Trích dẫn như `PM-04:0` mở đúng đoạn đã lưu trong nhóm Documents. Trích dẫn issue mở đúng thẻ trong nhóm Jira.
- Test Streamlit xác nhận chọn đúng báo cáo chờ duyệt, gửi quyết định cho đúng phiên bản và giữ đúng báo cáo đang mở sau khi duyệt.

## Chạy lại

```bash
python scripts/evaluate_w6.py --output-dir /tmp/w6-eval
pytest -q tests/test_w6_weekly_report_ui.py tests/test_w6_report_generation.py tests/test_w6_report_review.py tests/test_w6_reports.py
```

Dữ liệu theo ca, run ID và thời gian thực thi nằm trong [w6_eval.json](w6_eval.json). Log các bước và lần thử lại nằm trong [w6_eval_trace.log](w6_eval_trace.log).
