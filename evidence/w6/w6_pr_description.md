# Weekly Submission – W6

**Feature** · F03 + F04 — Báo cáo tuần và phê duyệt của PM.

**What I studied**

- Điều phối workflow nhiều bước, retry có giới hạn và xử lý thiếu nguồn.
- Gắn nhận định với bằng chứng RAG hoặc Jira và lưu bản chụp nguồn theo phiên bản.
- Kiểm tra quyền và phê duyệt đúng phiên bản ở FastAPI.

**What I built**

- Tạo báo cáo từ tài liệu và Jira mock. Python tính số liệu sprint, LLM soạn các mục có nguồn.
- Xác định dự án từ Bearer demo cho toàn bộ Report API. Quyết định duyệt và từ chối yêu cầu vai trò PM.
- Lưu phiên bản và sự kiện tạo, sửa, gửi duyệt, duyệt, từ chối và gửi mô phỏng. Phiên bản mới cần duyệt lại.
- Kiểm tra dữ kiện có cấu trúc trong nội dung mới. UI hiển thị nguồn và thay đổi giữa các phiên bản cho PM.

**How to run** · [Hướng dẫn khởi động và demo](w6_walkthrough.md).

**Results** · Workflow **10/10**, lỗi mô phỏng **3/3**, đủ điều kiện Gate 3 trong runner. **31 test offline** đạt, gồm W6 và regression W2/Jira. [Kết quả chi tiết và trace](W6_EVAL.md).

**Known failures / trade-offs**

- Bearer được dùng với tài khoản demo cục bộ. Gửi báo cáo tạo sự kiện mô phỏng.
- Server kiểm tra mã nguồn, ngày ISO, mã issue và trạng thái Jira ghi theo nhãn gốc. PM đối chiếu ý nghĩa của các nhận định còn lại với bằng chứng.
- Báo cáo cũ giữ nguyên lịch sử. Sự kiện `created` được ghi cho báo cáo tạo sau cập nhật.

**Demo link** · Chờ đính kèm bản ghi.

**PR link** · Điền khi mở PR.

**Next action** · Quay demo theo hướng dẫn và đính kèm evidence vào PR tuần.
