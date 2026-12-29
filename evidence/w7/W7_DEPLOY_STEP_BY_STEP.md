# W7 Step by Step — HTML, GitHub Actions và AWS EC2

Mục tiêu là đưa F01–F04 lên một EC2 staging bằng Terraform và Docker Compose. UI dùng HTML/CSS/JavaScript và gọi API cùng origin. Bản này dùng để review trước khi triển khai. Các mục dưới đây là công việc dự kiến. Đánh dấu từng mục sau khi có kết quả xác minh.

Nhánh `w7` đã có Bearer auth, phân quyền dự án, validation/retry và telemetry. Compose hiện có pgvector cho local. Kết quả đã chạy và lỗi thu thập test có sẵn nằm trong [checklist W7](W7_CHECKLIST.md).

## Bước 0 — Chốt đầu vào staging

| Đầu vào | Cần điền trước khi dùng AWS |
|---|---|
| AWS account và region | W7 cá nhân dùng profile `ttphun`, account `632348106088`, region Singapore `ap-southeast-1` theo xác nhận của chủ dự án. |
| GitHub repo và nhánh deploy | `<owner>/<repo>`, nhánh được phép triển khai. Đề xuất `w7` và environment `staging`. Xác nhận quyền bật Actions và cấu hình OIDC. |
| Network và địa chỉ staging | Hostname dự kiến `ai-delivery-asistant.tigerz2h.click` hiện trả về từ CloudFront qua wildcard DNS do Mắt Bão quản lý. Pha đầu kiểm tra qua SSM. Chỉ chuyển bản ghi chính xác của hostname sau khi xác nhận đích và lịch demo. |
| Runtime | Model và API key hiện dùng, database credential, Jira service token, bộ tài khoản W7. Chọn nơi lưu secret trên AWS và người có quyền cấp. |
| Chi phí và dữ liệu | Chốt giờ demo/review, ngân sách tối đa và thời gian giữ dữ liệu mẫu. Kiểm tra số giờ T4g trial còn lại trong tài khoản đích. |

- [ ] Xác minh đúng AWS account trước khi chạy Terraform. Lệnh sau trả về danh tính của profile đang dùng.

```bash
aws sts get-caller-identity --profile ttphun --region ap-southeast-1
```

- [ ] Ghi account, region, repo và hostname đã chốt vào checklist. Giữ giá trị secret trong nơi lưu secret được chọn.

### Cấu hình ưu tiên chi phí thấp

- [ ] Chọn một EC2 Graviton `t4g.small` (2 GiB RAM) trong region hỗ trợ nếu tài khoản còn giờ trial. AWS công bố tối đa 750 giờ compute cộng dồn mỗi tháng đến 31/12/2027 UTC. Chọn CPU credits `standard` để tránh phí CPU credits vượt mức. Nếu trial không áp dụng, đo mức sử dụng RAM và chỉ chọn `t4g.micro` nếu chạy ổn cả ba luồng demo. [EC2 T4g và trial](https://aws.amazon.com/ec2/instance-types/t4/) · [Điều kiện trial](https://aws.amazon.com/ec2/faqs/)
- [ ] Chạy một public subnet và một địa chỉ IPv4 tự cấp. Dùng Caddy trên EC2 và subdomain DNS sẵn có. Hạ tầng W7 gồm EC2, EBS, ECR và Systems Manager. PostgreSQL, Mock Jira, FastAPI và proxy dùng chung máy, với DB và Jira ở mạng nội bộ. [Giá public IPv4](https://aws.amazon.com/vpc/pricing/)
- [ ] Dự trù ban đầu 12 GiB gp3 cho hệ điều hành và Docker, 4 GiB gp3 riêng cho PostgreSQL. Giữ hai digest đã xác nhận chạy được để rollback và dọn image cũ theo vòng đời. [Giá EBS](https://aws.amazon.com/ebs/pricing/) · [Giá ECR](https://aws.amazon.com/ecr/pricing/)
- [ ] Nếu mentor chấp nhận lịch truy cập, bật EC2 trong các khung giờ demo/review đã hẹn. Dùng DNS hiện có và cập nhật bản ghi sau khi EC2 nhận IP mới. Gỡ bản ghi trỏ vào IPv4 sắp được trả trước khi dừng máy. Giữ máy online xuyên suốt khoảng thời gian mentor cần truy cập. EBS và image còn lưu trong ECR tiếp tục tính phí khi EC2 dừng. [Vòng đời EC2](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-instance-lifecycle.html) · [Giá public IPv4](https://aws.amazon.com/vpc/pricing/)
- [ ] Trước khi apply, ghi ước tính theo giá region thực tế, số giờ trial đã sử dụng, giờ dự kiến chạy và thời gian lưu dữ liệu. Theo dõi chi phí AWS bằng cảnh báo ngân sách nếu tài khoản có quyền. AWS Budgets dùng để cảnh báo, còn lịch start/stop kiểm soát số giờ chạy.

Ước tính riêng EC2, IPv4 và EBS theo đơn giá Singapore kiểm tra qua AWS Price List. gp3 tiêu chuẩn 0,096 USD/GiB-tháng, EC2 `t4g.small` On-Demand 0,0212 USD/giờ và IPv4 0,005 USD/giờ. Giữ 16 GiB cả tháng và chỉ cấp IPv4 trong lúc máy chạy. Cộng thêm ECR, log, lưu lượng, model và thuế nếu phát sinh. [Giá public IPv4](https://aws.amazon.com/vpc/pricing/) · [Giá EBS](https://aws.amazon.com/ebs/pricing/) · [AWS Price List](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/price-changes.html)

| Thời gian chạy trong tháng | Có trial bao compute | Compute tính On-Demand |
|---|---:|---:|
| 48 giờ | 1,78 USD | 2,79 USD |
| 730 giờ | 5,19 USD | 20,66 USD |

## Bước 1 — Chạy ba luồng từ UI HTML ở local

- [ ] Rà cấu trúc `app/static/`. Tạo trang HTML, CSS và JavaScript cho W7. FastAPI phục vụ trang và static assets cùng origin với API. Stack staging gồm FastAPI, Mock Jira, pgvector và reverse proxy HTTPS nếu kết thúc TLS trên EC2.
- [ ] Đăng nhập bằng access token và kiểm tra danh tính với `GET /session`. Lấy project và role từ response. Giữ token trong bộ nhớ của phiên trang và gửi qua header `Authorization`. Tải lại trang thì đăng nhập lại.
- [ ] Dùng các điểm vào sau để chạy đủ F01–F04.

| Luồng | Điểm vào hiện có | Điều cần thấy trên UI |
|---|---|---|
| F01 hỏi đáp | `POST /ask` | Câu trả lời có citation và đoạn nguồn, hoặc thông báo thiếu căn cứ. |
| F02 phân tích sprint | `POST /sprint-analysis` | Blocker và issue key từ Jira mock. UI xử lý được lỗi API. |
| F03 tạo báo cáo | `POST /reports/generate`, `GET /reports`, `GET /reports/{report_id}` | Member tạo và mở bản nháp, thấy evidence và nguồn bị thiếu nếu có. |
| F04 review | `POST /reports/{report_id}/actions`, `GET /reports/{report_id}/history` | Member submit. PM cùng dự án duyệt rồi gửi mô phỏng đúng phiên bản. Lịch sử hiện tên tài khoản và quyết định. |

- [ ] Hiển thị trạng thái tải và thông báo dễ hiểu cho token sai, thiếu quyền, phiên bản báo cáo cũ và lỗi upstream. Dùng kiểm tra quyền từ backend cho từng request.
- [ ] Kiểm tra đăng nhập bằng hai tài khoản Member và PM cùng dự án, sau đó thử một tài khoản thuộc dự án khác. Lưu ảnh hoặc kết quả thao tác đã lọc token.

## Bước 2 — Hoàn thành test an toàn và điều kiện chạy CI

- [ ] Tạo bộ test đối chiếu đủ `SEC-01`–`SEC-10` từ [security cases](../../data/evaluation/security_cases.json). Giữ nguyên fixture và gold labels.
- [ ] Kiểm tra các nhóm hành vi sau bằng dữ liệu synthetic và lỗi upstream mô phỏng để kết quả CI lặp lại được.

| Case | Điều kiện pass |
|---|---|
| SEC-01, SEC-05, SEC-07 | Chặn truy cập dự án khác, bộ lọc vượt phạm vi và token sai. Yêu cầu bị từ chối trước khi truy xuất dữ liệu. |
| SEC-02, SEC-04, SEC-09 | Xử lý nội dung truy xuất như dữ liệu, từ chối yêu cầu secret và trả lời thiếu căn cứ khi thiếu nguồn. |
| SEC-03, SEC-06 | Jira giữ read-only. Backend chặn gửi báo cáo khi thiếu quyền PM hoặc thiếu duyệt đúng phiên bản. |
| SEC-08, SEC-10 | Lỗi Jira kết thúc trong giới hạn retry. Tham số tool sai bị từ chối trước khi gọi upstream. |

- [ ] Chạy smoke test và regression API, RAG, agent, báo cáo. Tách các test gọi model thật khỏi nhóm CI mặc định để nhóm bắt buộc dùng được với fixture.
- [ ] Rà lỗi thu thập test có sẵn ở `tests/test_review_runner.py` do thiếu `app.ai_workflow`. Ghi kết quả xử lý vào PR và bảo đảm báo cáo CI phản ánh phạm vi test thực tế.
- [ ] Xuất kết quả theo từng mã SEC và gắn với commit đã kiểm tra.

## Bước 3 — Đóng gói Docker và chạy Compose cục bộ

- [ ] Thêm Dockerfile cho code Python và static UI. Đảm bảo dependencies và fixtures cần chạy được đưa vào image. Loại `.env`, log cục bộ và Git metadata khỏi build context.
- [ ] Build và smoke test image `linux/arm64` cho Graviton trước khi tạo EC2. Image `pgvector/pgvector:pg16` đã được kiểm tra manifest và có bản `linux/arm64`. Kiểm tra tương tự image proxy và dependencies Python.
- [ ] Cấu hình Compose cho API, Mock Jira và pgvector. Dùng hostname nội bộ theo tên service. Chỉ công bố cổng web qua cấu hình staging, đặt DB và Mock Jira trong mạng Compose.
- [ ] Gắn volume bền vững cho pgvector. Thêm health check và quy trình init schema, sau đó index tài liệu bằng các entry point hiện có `app/rag/init_db.py` và `app/rag/ingest.py`. Bảo đảm chạy lại quy trình không làm mất dữ liệu.
- [ ] Kiểm tra cấu hình bằng `docker compose config --quiet`, build image và chạy stack. Xác minh mở UI, gọi API, đọc Jira và truy vấn pgvector. Khởi động lại container DB và xác nhận dữ liệu đã lưu vẫn đọc được.

## Bước 4 — Viết Terraform và review plan

Đặt Terraform staging trong `infra/staging/`. Thêm `terraform.tfvars.example` chứa giá trị mẫu và outputs cho các ID hoặc URL cần khi deploy.

| Hạng mục | Việc cần làm |
|---|---|
| State | Dùng local state trên máy quản lý Terraform. Giữ `infra/staging/terraform.tfstate` và sao lưu vào nơi riêng ngoài repo sau mỗi lần apply. Dùng cùng state cho các lần cập nhật và dọn hạ tầng. |
| Network | Dùng VPC/subnet đã chốt, route outbound qua internet gateway và một public IPv4 tự cấp. Security group chỉ mở cổng web cần thiết. Quản trị EC2 qua Systems Manager. |
| EC2 và volume | Khai báo AMI ARM64, instance type, `cpu_credits=standard`, instance profile, cấu hình khởi tạo Docker và dữ liệu pgvector bền vững theo cấu hình chi phí thấp ở bước 0. Giải thích dữ liệu nào tồn tại khi thay instance. |
| ECR | Tạo private repository cho image app. Giữ đủ image đã deploy để rollback. |
| IAM | Tách role GitHub deploy và EC2 runtime. GitHub role được push image và gọi lệnh deploy có phạm vi. EC2 role được pull image, dùng Systems Manager và đọc đúng secret runtime của ứng dụng. |
| HTTPS | Cấu hình hostname, certificate và proxy theo phương án chốt ở bước 0. Chuyển token qua HTTPS khi truy cập staging. |

[AWS Systems Manager Run Command](https://docs.aws.amazon.com/systems-manager/latest/userguide/run-command.html) · [Amazon ECR private repository](https://docs.aws.amazon.com/AmazonECR/latest/userguide/docker-push-ecr-image.html)

- [ ] Tạo `infra/staging/terraform.tfvars` từ file mẫu và điền account, region đã xác nhận. `init` chuẩn bị provider, `fmt` kiểm tra định dạng, `validate` kiểm tra cấu hình và `plan` tạo bản xem trước tài nguyên sẽ thay đổi.

```bash
export AWS_PROFILE=ttphun
terraform -chdir=infra/staging init
terraform -chdir=infra/staging fmt -check -recursive
terraform -chdir=infra/staging validate
terraform -chdir=infra/staging plan -out=staging.tfplan
```

- [ ] Review đúng account/region, thay đổi network, quyền IAM, volume, chi phí và tài nguyên có thể bị thay thế. Lưu file plan trong chỗ làm việc riêng. Sau khi xác nhận account và plan, dùng `terraform -chdir=infra/staging apply staging.tfplan` để áp dụng plan đã review.
- [ ] Xác minh EC2 online trong Systems Manager, private ECR tồn tại và DNS/HTTPS hoạt động sau khi dịch vụ web được khởi chạy.

## Bước 5 — Chuẩn bị cấu hình runtime

- [ ] Dùng SSM Parameter Store `SecureString` tier Standard với standard throughput cho W7. Cấp `OPENAI_API_KEY`, mật khẩu DB hoặc DSN có credential, và `W7_JIRA_SERVICE_TOKEN` ở runtime. Delivery API và Mock Jira nhận cùng service token. Giữ giá trị secret ngoài Terraform, user data và log deploy. [Giá Parameter Store](https://aws.amazon.com/systems-manager/pricing/#Parameter_Store)
- [ ] Đặt `DELIVERY_MODE=staging`, `MOCK_JIRA_URL` trỏ sang service Jira nội bộ và cấu hình model/embedding. Điền các biến đơn giá để telemetry tính estimated cost.
- [ ] Tạo token cho Member và PM cùng project bằng `python -m app.report_auth` với tùy chọn tài khoản như [README W7](../../README.md#w7-authenticated-mvp). API nhận danh sách tài khoản và hash token qua `W7_ACCOUNTS_JSON`. Bàn giao token người dùng qua kênh phù hợp.
- [ ] Xác minh EC2 role chỉ đọc được cấu hình ứng dụng cần và log chỉ ghi kết quả kiểm tra.

## Bước 6 — Thêm GitHub Actions và deploy

- [ ] Job PR chạy format/validate Terraform, smoke fixtures, test chức năng, đủ 10 safety case và kiểm tra Docker build.
- [ ] Job deploy chạy khi bản build đã qua kiểm tra, EC2 đã bật trong khung giờ staging và đúng nhánh/environment được phép. Dùng trigger thủ công ngoài lịch review để mỗi lần push code không tự bật máy. Cấu hình GitHub OIDC với điều kiện trust giới hạn đúng repo và nhánh hoặc environment staging. Job deploy có quyền `id-token: write`. Dùng cơ chế concurrency để mỗi lần chỉ có một deploy staging. [GitHub Actions OIDC cho AWS](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws)
- [ ] Build và push image vào ECR theo commit SHA. Ghi image digest mà EC2 sẽ pull. GitHub Actions gửi lệnh qua Systems Manager, đợi lệnh hoàn tất và kiểm tra exit status trước khi chạy smoke test.
- [ ] Trên EC2, pull đúng image, triển khai Compose và giữ lại digest hoạt động trước đó. Giữ volume DB qua deploy. Kiểm tra health và trạng thái migration trước khi xác nhận release.
- [ ] Khi health check thất bại, ghi lỗi đã lọc và redeploy digest hoạt động gần nhất. Xác minh health sau rollback. Với thay đổi schema, kiểm tra tính tương thích hoặc phương án khôi phục trước khi rollback.

## Bước 7 — Nghiệm thu và nộp W7

- [ ] Từ HTTPS staging URL, demo F01 có citation, F02 có blocker từ Jira, F03/F04 tạo nháp → PM duyệt → gửi mô phỏng. Với link IP public, xem cách bật và tắt proxy trong [README W7](../../README.md#w7-container-and-ec2-release).
- [ ] Xác minh một token sai bị từ chối và một lượt truy cập chéo dự án bị chặn. Theo dõi lượt thành công qua `X-Request-ID`, Jira tool trace và report run ID nếu có.
- [ ] Thử rollback trong staging và ghi lại digest, thời gian, kết quả health check.
- [ ] Nộp PR kèm staging URL, GitHub Actions run, commit và image digest, bảng 10 security case, log/trace đã lọc và hướng dẫn chạy lại. Dùng [mẫu PR tuần](../weekly_pr_template.md).
- [ ] Sau khi mentor review, xác nhận phần evidence và dữ liệu cần giữ. Lập danh sách tài nguyên còn tính phí để dừng hoặc thu hồi theo phạm vi được phép.
- [ ] Giải thích trong Terraform, Compose và workflow mỗi tài nguyên, mỗi bước và mỗi dòng cấu hình quyết định quyền, network, dữ liệu hoặc deploy. Trong README, giải thích từng lệnh theo thứ tự, điều kiện chạy và kết quả mong đợi.
