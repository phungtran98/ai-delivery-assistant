# Review tình huống vận hành — Báo cáo tuần W6 s

Tài liệu này rà các tình huống có thể gặp khi **Member tạo báo cáo, PM duyệt và phiên bản đã duyệt được gửi**. Mỗi ca ghi rõ hành vi có trong W6, cách xử lý đề xuất và điều kiện kiểm thử. Các kịch bản bên dưới là giả định để review nghiệp vụ, dựa trên code và dữ liệu giả lập của repo.

[Mô tả workflow hiện tại](W6_WORKFLOW_GUIDE.md) · [Mentor code review](W6_MENTOR_CODE_REVIEW.md) · [Kết quả eval đã lưu](W6_EVAL.md)

## Sơ đồ workflow đề xuất

Sơ đồ áp dụng cho chính sách **báo cáo cần phản ánh dữ liệu mới nhất đến lúc gửi**. Kiểm tra lại Jira, yêu cầu cập nhật và tạo lại dưới cùng report ID là các bước đề xuất. [Sơ đồ của W6 hiện tại](W6_WORKFLOW_GUIDE.md)

### Luồng tổng thể từ tạo nháp đến gửi

```mermaid
flowchart TD
    Start["Member tạo báo cáo"] --> Load["FastAPI lấy dữ liệu RAG và Jira, tính số liệu"]
    Load --> Usable{"Còn bằng chứng sử dụng được?"}
    Usable -->|Không| CreateError["Báo lỗi nguồn và cho Member thử lại"]
    CreateError --> Load
    Usable -->|Có| Model["LLM soạn báo cáo từ bằng chứng"]
    Model --> Valid{"Schema và trích dẫn hợp lệ?"}
    Valid -->|Sai sau retry| ModelError["Hiện lỗi tạo nháp và mã trace"]
    Valid -->|Hợp lệ| Draft["Lưu nháp cùng bằng chứng, phiên bản và cảnh báo nếu thiếu nguồn"]
    Draft --> Review["Member gửi duyệt phiên bản hiện hành"]
    Review --> Queue["PM mở danh sách Chờ duyệt, xem báo cáo và nguồn"]
    Queue --> Decision{"Quyết định của PM"}
    Decision -->|Từ chối| Rejected["Lưu rejected và lý do, chặn gửi"]
    Decision -->|Cần sửa nội dung| Request["PM ghi lý do và yêu cầu cập nhật"]
    Decision -->|Duyệt| Check["FastAPI kiểm tra quyền, phiên bản và đọc lại Jira"]
    Check --> Result{"Kết quả kiểm tra"}
    Result -->|Nguồn đổi và ảnh hưởng báo cáo| Diff["Hiện ticket đã đổi và các trường bị ảnh hưởng"]
    Diff --> Request
    Result -->|Không đọc được Jira| Retry["Giữ phiên bản đang xem, hiện Thử lại"]
    Retry --> Check
    Result -->|Phiên bản hoặc trạng thái đã đổi| Reload["Đọc lại quyết định đã lưu và phiên bản hiện hành"]
    Result -->|Nguồn còn phù hợp| Approved["Lưu approved cho đúng phiên bản và ghi lịch sử"]
    Request --> Regenerate["Member sửa nội dung hoặc tạo lại từ nguồn mới"]
    Regenerate --> Refresh{"Cập nhật thành công?"}
    Refresh -->|Không| RefreshError["Giữ bản cũ, hiện lỗi và cho Member thử lại"]
    RefreshError --> Regenerate
    Refresh -->|Có| New["Lưu phiên bản mới ở draft dưới cùng report_id"]
    New --> Review
    Approved --> Send["Người có quyền bấm gửi mô phỏng"]
    Send --> Gate{"Phiên bản đã duyệt còn hiện hành, đủ bằng chứng và nguồn còn phù hợp?"}
    Gate -->|Đạt| Sent["Ghi một sự kiện sent cho phiên bản"]
    Gate -->|Ticket đã đổi| Diff
    Gate -->|Thiếu bằng chứng| Request
    Gate -->|Không xác minh được Jira| SendRetry["Giữ quyết định đã lưu, cho thử gửi lại"]
    SendRetry --> Send
    Gate -->|Phiên bản hoặc trạng thái đã đổi| Reload
```

- **PM yêu cầu cập nhật**, kèm lý do. **Member** có thao tác sửa hoặc tạo phiên bản từ nguồn mới. Nếu Jira đổi sau khi v1 đã duyệt, giữ quyết định của v1 trong lịch sử và yêu cầu duyệt riêng cho bản cập nhật.
- Khi báo cáo chỉ có một nguồn, Member vẫn có thể mở bản nháp để xem phần dữ kiện có được. Điều kiện gửi được kiểm tra lại trên server. Nếu không còn bằng chứng hoặc đầu ra model lỗi sau retry, màn hình tạo báo cáo đưa người dùng về thao tác thử lại.
- Khi người dùng thử lại sau khi mất phản hồi lúc tạo, dùng lại mã yêu cầu của lần bấm đó để tìm bản đã lưu. Khi thử gửi lại đúng phiên bản đã gửi và vẫn đáp ứng điều kiện, trả về sự kiện gửi cũ. Xem [ca mất phản hồi](#6-mạng-ngắt-sau-khi-bấm-tạo-hoặc-gửi).

### Ca BETA-103 đổi trạng thái trong lúc PM xem v1

```mermaid
sequenceDiagram
    actor Member as Member
    actor PM as PM
    participant UI as Weekly Report
    participant API as FastAPI
    participant Jira as Jira
    participant DB as PostgreSQL

    Member->>UI: Tạo và gửi duyệt v1
    UI->>API: Gửi duyệt report ID và v1
    API->>DB: Ghi awaiting_review và snapshot v1
    Note over Jira,DB: Jira đổi BETA-103 từ Blocked sang Done và xóa blocker
    PM->>UI: Mở v1 và bấm Approve
    UI->>API: Duyệt report ID và v1
    API->>DB: Đọc v1 và bằng chứng đã lưu
    API->>Jira: Đọc lại danh sách issue của sprint
    alt Jira trả dữ liệu đã đổi
        Jira-->>API: BETA-103 là Done và blocker đã được xóa
        API-->>UI: 409 report_sources_changed kèm phần thay đổi
        UI-->>PM: Hiện v1 cần cập nhật và nút Yêu cầu cập nhật
        PM->>UI: Yêu cầu cập nhật v1 và ghi lý do
        UI->>API: Ghi yêu cầu cập nhật cho đúng report ID và v1
        API->>DB: Lưu lý do và người yêu cầu, giữ snapshot v1
        UI-->>Member: Hiện việc cần cập nhật và nút Tạo lại báo cáo
        Member->>UI: Tạo lại từ nguồn mới
        UI->>API: Yêu cầu tạo phiên bản kế tiếp của v1
        API->>Jira: Đọc issue mới và tính lại chỉ số sprint
        API->>DB: Lưu v2 ở draft cùng report ID
        Member->>UI: Gửi v2 duyệt
        UI->>API: Gửi duyệt report ID và v2
        API->>DB: Ghi awaiting_review cho v2
        UI-->>PM: Hiện v2 trong hàng chờ duyệt
    else Jira timeout
        API-->>UI: Chưa xác minh được Jira
        UI-->>PM: Hiện nút Thử lại, giữ nguyên trạng thái v1
    else Jira phù hợp với snapshot
        API->>DB: Khóa dòng, kiểm tra lại v1 và lưu quyết định
        DB-->>API: Quyết định đã lưu hoặc xung đột
        API-->>UI: Hiện kết quả mới nhất của v1
    end
```

Kiểm tra phiên bản và trạng thái trong giao dịch là bước sau cùng trước khi ghi quyết định. Nếu một tab khác đã duyệt, từ chối hoặc chuyển sang phiên bản mới trong lúc nạp Jira, API trả xung đột và giao diện tải lại kết quả đã ghi. Xem [ca hai tab quyết định đồng thời](#3-hai-tab-ra-quyết-định-khác-nhau-cho-cùng-một-báo-cáo).

## 1. Ticket thay đổi trong lúc chờ PM duyệt hoặc sau duyệt, trước khi gửi

**Ví dụ.** Báo cáo BETA Sprint 12 v1 ghi `BETA-103` đang `Blocked`. Trước khi PM duyệt, Jira chuyển issue sang `Done` và xóa blocker.

**Hiện tại.** W6 giữ đoạn bằng chứng Jira đã dùng khi tạo v1. API duyệt và gửi kiểm tra trạng thái, phiên bản và điều kiện gửi theo dữ liệu đã lưu. Luồng này chưa đọc lại Jira để phát hiện thay đổi ở nguồn.

**Đề xuất cho báo cáo cần dữ liệu mới nhất.**

1. Khi PM mở v1, hiển thị cảnh báo cập nhật cùng khác biệt cụ thể, ví dụ `BETA-103: Blocked → Done`. So sánh tập issue thuộc sprint và các trường thực sự ảnh hưởng đến báo cáo, như trạng thái, hạn hoặc blocker.
2. Khi PM duyệt hoặc khi người có quyền bấm gửi, FastAPI kiểm tra lại. Nếu thay đổi làm lệch báo cáo, API trả `409 report_sources_changed`. UI hiện đúng khác biệt và đưa ra thao tác **Yêu cầu cập nhật** cho PM.
3. Member mở yêu cầu cập nhật và chọn **Tạo lại báo cáo**. FastAPI lấy nguồn mới, tính lại số liệu và lưu v2 ở trạng thái `draft` dưới cùng `report_id`. Member gửi v2 duyệt lại. V1 vẫn mở được với bằng chứng và lịch sử cũ.
4. Nếu bước kiểm tra Jira bị lỗi, UI ghi **Chưa xác minh được dữ liệu Jira** và cho thử lại. Điều kiện gửi của workflow cần dữ liệu mới nhất vẫn chưa đạt cho đến khi kiểm tra thành công.

**Kiểm thử.** Đổi `BETA-103` từ `Blocked` sang `Done` và bỏ blocker sau khi phát hành nháp v1. Kiểm tra nút duyệt hoặc gửi bị chặn theo chính sách, có hành động tiếp theo trên UI, bằng chứng v1 còn nguyên, v2 tính lại số liệu và cần PM duyệt riêng. Thêm ca đổi một trường mà báo cáo không dùng để xác nhận nó không mở lại luồng duyệt.

**Quyết định nghiệp vụ cần chốt.** Báo cáo **chốt theo kỳ** có thể giữ ảnh chụp tại mốc chốt và ghi nhận thay đổi sau mốc ở mục riêng. Báo cáo **cập nhật đến lúc gửi** kiểm tra lại nguồn trước khi phát hành. Jira mock chỉ trả trạng thái hiện tại, vì vậy để phân biệt đúng thay đổi trước hay sau mốc chốt cần lịch sử trạng thái từ Jira thật. [Workflow tạo nháp](../../app/report_workflow.py) · [Kiểm tra trạng thái gửi](../../app/reports.py#L150)

## 2. Member phát hiện lỗi sau khi bấm Submit for review

**Hiện tại.** API chặn sửa nội dung khi phiên bản ở `awaiting_review`. PM có thể từ chối, sau đó sửa nội dung sẽ tạo phiên bản `draft` mới.

**Đề xuất.** Cho Member có quyền **Rút yêu cầu duyệt** khi phiên bản hiện hành còn chờ quyết định. Ghi người rút, thời điểm và phiên bản. Khi Member chỉnh nội dung sau khi rút, tạo phiên bản mới và để Member gửi duyệt lại. Nếu PM đã xử lý trong lúc thao tác, UI tải lại trạng thái và hiển thị quyết định đã lưu.

**Kiểm thử.** Rút v1 đang chờ duyệt, sửa thành v2, rồi thử duyệt từ một tab vẫn mở v1. Server chặn thao tác trên phiên bản cũ và lịch sử vẫn cho thấy lượt gửi duyệt và rút. [Kiểm tra sửa và phiên bản](../../app/reports.py#L116)

## 3. Hai tab ra quyết định khác nhau cho cùng một báo cáo

**Ví dụ.** Một tab bấm **Approve** trong khi tab khác bấm **Reject** cho cùng v1.

**Hiện tại.** PostgreSQL khóa dòng báo cáo trong transaction. Request đến sau kiểm tra lại trạng thái nên bị chặn với `409` nếu phiên bản đã được quyết định.

**Đề xuất.** Khi nhận xung đột, UI tải lại bản đang xem và hiện rõ quyết định đã ghi, người thực hiện, thời điểm và phiên bản. PM có thể tiếp tục đọc lịch sử từ chính màn hình đó.

**Kiểm thử.** Gửi hai quyết định đồng thời cho một bản đang chờ duyệt. Chỉ một quyết định được lưu, request kia trả `409`, trạng thái cuối khớp đúng event đã ghi. [Giao dịch review](../../app/reports.py#L169)

## 4. Báo cáo gắn đúng mã nguồn nhưng diễn giải sai

**Ví dụ.** Nhận định dẫn `REQ-01` nhưng ngày release trong nhận định khác ngày ghi ở đoạn trích.

**Hiện tại.** Workflow kiểm tra mã nguồn có trong tập bằng chứng và lưu đoạn trích để PM đối chiếu. Ca này vẫn cần kiểm tra ý nghĩa của nhận định. Khi sửa văn bản báo cáo, bản mới dùng lại snapshot trước đó.

**Đề xuất.** Cho PM ghi điều cần sửa tại dòng có vấn đề. Với dữ kiện có cấu trúc như trạng thái, hạn hoặc tổng số issue, backend nên tính hoặc đối chiếu trực tiếp. Với diễn giải tài liệu, giữ đoạn trích ngay cạnh nội dung để PM đối chiếu trước khi duyệt. Nếu người soạn thêm một claim mới, xác nhận nguồn cho claim đó khi tạo phiên bản kế tiếp.

**Kiểm thử.** Bơm một claim sai ngày với mã tài liệu hợp lệ. Hệ thống từ chối hoặc đánh dấu chính xác claim cần PM kiểm chứng. Đoạn trích gốc vẫn mở được để thấy sự khác biệt. [Kiểm tra mã nguồn và dựng báo cáo](../../app/report_workflow.py#L135) · [Kết quả mentor review](W6_MENTOR_CODE_REVIEW.md)

## 5. Jira hoặc RAG lỗi lúc tạo nháp rồi hồi phục

**Hiện tại.** W6 thử lại có giới hạn. Nếu một nguồn vẫn dùng được, API có thể lưu nháp một phần với `missing_sources`. PM có thể xem và duyệt, nhưng API chặn gửi khi nguồn bắt buộc bị thiếu.

**Đề xuất.** Hiển thị rõ nguồn đang thiếu và đặt **Tạo lại với dữ liệu mới** ngay cạnh cảnh báo cho Member. Giữ nguyên nháp và bằng chứng cũ để theo dõi. Phiên bản mới hiển thị kết quả lấy lại dữ liệu và cần duyệt lại.

**Kiểm thử.** Bơm lỗi Jira trong lần tạo đầu. Xác nhận báo cáo báo thiếu Jira và chặn gửi. Khôi phục Jira, tạo bản mới, kiểm tra cảnh báo được gỡ khi dữ liệu đã đầy đủ và bản mới vẫn bắt đầu ở trạng thái `draft`. [Ca lỗi đã eval](W6_EVAL.md)

## 6. Mạng ngắt sau khi bấm tạo hoặc gửi

**Hiện tại.** Gửi lặp cùng phiên bản đã duyệt trả về cùng một sự kiện `sent`. Với tạo báo cáo, mỗi request thành công có thể lưu một nháp riêng.

**Đề xuất.** Dùng một mã yêu cầu cho mỗi lần người dùng chủ động bấm **Tạo báo cáo**, trong phạm vi người dùng và project. Khi thao tác trước đã ghi DB nhưng phản hồi bị mất, lần thử lại cùng yêu cầu mở bản nháp đã lưu. Một yêu cầu tạo mới vẫn cho phép tạo thêm báo cáo cho cùng kỳ.

**Kiểm thử.** Mô phỏng lưu thành công nhưng mất phản hồi. Thử lại cùng yêu cầu để xác nhận trả lại cùng report ID. Một request tạo mới có mã riêng được xử lý độc lập. Chạy thêm hai lượt gửi đồng thời để xác nhận chỉ ghi một event gửi cho mỗi phiên bản. [Lưu nháp và gửi mô phỏng](../../app/reports.py)

## Ưu tiên trong backlog

1. **Thống nhất kiểm tra danh tính, quyền project và quyền thao tác ở mọi API báo cáo.** Các route review đã dùng bearer demo, còn tạo/sinh/đọc theo ID đang dùng header project. Nếu nghiệp vụ quy định Member tạo báo cáo, kiểm tra vai trò ở cả FastAPI. Bằng chứng do client gửi với nháp thủ công cũng cần được xác minh đúng phạm vi trước khi dùng để phát hành. [Review phân quyền và xuất xứ bằng chứng](W6_MENTOR_CODE_REVIEW.md)
2. **Hoàn thiện đường xử lý khi nguồn đổi hoặc thiếu.** PM yêu cầu cập nhật, Member lấy lại nguồn và tạo phiên bản mới, PM duyệt đúng phiên bản đó.
3. **Hoàn thiện các tình huống gián đoạn.** Rút yêu cầu, thao tác đồng thời, phản hồi bị mất và cập nhật UI phù hợp với kết quả server.

Các dòng **Kiểm thử** trong tài liệu là tiêu chí đề xuất cho từng ca. Những ca đã được chạy trong W6 có kết quả và trace riêng trong [W6_EVAL.md](W6_EVAL.md).
