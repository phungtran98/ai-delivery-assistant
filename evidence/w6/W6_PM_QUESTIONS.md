# Câu hỏi PM review tuần 6

**Demo mở đầu.** Tạo báo cáo cho BETA · Sprint 12, mở nguồn của một blocker và thử gửi trước khi PM duyệt. Sau đó để PM duyệt và gửi mô phỏng.

1. **Báo cáo này giúp PM ra quyết định gì?** Trong hai blocker, cái nào cần xử lý trước, ai phụ trách và bước tiếp theo là gì? Nếu Jira chưa ghi người phụ trách, báo cáo thể hiện thế nào?

   **Trả lời mẫu.** Em đề xuất PM ưu tiên gỡ phụ thuộc API contract vì cả `BETA-103` và `BETA-107` đều đang bị chặn vì cùng lý do và có cùng hạn 17/11/2026. Dữ liệu hiện có chưa đủ để xếp một issue cao hơn issue còn lại. Bước tiếp theo là xác nhận ai chịu trách nhiệm cung cấp API contract và khi nào có thể bàn giao. Nếu nguồn chưa ghi người phụ trách, em đánh dấu là chưa xác nhận và để PM chỉ định.

2. **Bốn issue quá hạn được tính theo ngày chốt nào?** Mở một issue để giải thích vì sao nó được tính. Nếu issue đang `Done` nhưng thiếu ngày hoàn thành, báo cáo có phân biệt trạng thái hiện tại với việc hoàn thành trong tuần không?

   **Trả lời mẫu.** Python tính theo ngày cuối kỳ, 20/11/2026. Issue được tính quá hạn khi có hạn trước ngày chốt và trạng thái khác `Done`. Ví dụ, `BETA-103` có hạn 17/11/2026 và đang `Blocked`, nên được tính. Báo cáo ghi `BETA-101` và `BETA-106` đang `Done` theo dữ liệu Jira hiện có và nêu rõ chưa xác định được ngày hoàn thành trong tuần.

3. **Nếu hai tài liệu ghi hai ngày release khác nhau, PM thấy gì khi duyệt?** Mở cả hai đoạn nguồn để PM tự đối chiếu.

   **Trả lời mẫu.** Trong ca ALPHA, báo cáo nêu cả hai mốc 10/12/2026 từ `REQ-01` và 03/12/2026 từ `PM-03`, kèm trích dẫn cho từng mốc. PM có thể mở hai đoạn bằng chứng đã lưu và xác nhận mốc chính thức với người phụ trách.

4. **Nếu Jira bị timeout, PM nhận ra dữ liệu đang thiếu ở đâu?** Báo cáo phân biệt thế nào giữa “chưa lấy được dữ liệu” và “không có blocker”? Sau khi PM duyệt, hệ thống có chặn gửi bản thiếu dữ liệu không?

   **Trả lời mẫu.** Sau hai lần gọi Jira đều timeout, bản nháp ghi cảnh báo thiếu nguồn Jira và các chỉ số sprint hiển thị chưa có dữ liệu. Số blocker bằng 0 chỉ có ý nghĩa khi truy vấn Jira thành công và dữ liệu trả về xác nhận không có blocker. Ca lỗi trong eval cho thấy API vẫn chặn gửi bản thiếu bằng chứng sau khi PM duyệt.

5. **Nếu member sửa nội dung sau khi PM đã duyệt, chuyện gì xảy ra?** Demo việc bản sửa cần được duyệt lại và mở lịch sử để xem ai đã duyệt phiên bản nào.

   **Trả lời mẫu.** Phê duyệt gắn với phiên bản cụ thể. Sửa nội dung bản đã duyệt tạo phiên bản mới ở trạng thái `draft`. Em phải gửi phiên bản mới để PM duyệt trước khi gửi báo cáo. Lịch sử giữ quyết định trên phiên bản cũ, người duyệt và thời điểm duyệt.

6. **Ca eval nào chứng minh rõ nhất hệ thống chặn gửi sai hoặc gửi trùng?** Mở kết quả và trace. Giải thích runner kiểm tra điều gì để xác nhận gửi trước duyệt bị chặn hoặc hai yêu cầu gửi chỉ tạo một bản ghi.

   **Trả lời mẫu.** Ca `W6-09` thử gửi trước khi PM duyệt, kiểm tra API từ chối và lịch sử không có sự kiện `sent`. Ca `W6-06` gửi hai lần cùng phiên bản đã duyệt, kiểm tra hai lần trả về cùng sự kiện và lịch sử chỉ có một bản ghi gửi mô phỏng. Lần chạy lại đạt 10/10 ca workflow và 3/3 ca xử lý lỗi.

**Nếu chỉ có thời gian cho một lượt demo.** Mở nguồn của một blocker, duyệt báo cáo, sửa nội dung và thử gửi bản sửa trước khi duyệt lại.
