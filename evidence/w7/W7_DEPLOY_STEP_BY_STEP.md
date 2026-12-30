# W7 staging trên ECS Fargate

## Sơ đồ triển khai

### 1. Dựng hạ tầng lần đầu

```mermaid
flowchart TD
    LOCAL["Máy bạn · profile ttphun · Singapore"] --> STATE["Khởi tạo backend S3 riêng cho Terraform state"]
    STATE --> ZIP["Build ZIP Mock Jira để Terraform tạo Lambda lần đầu"]
    ZIP --> PLAN["Terraform plan · review tài nguyên và chi phí"]
    PLAN --> APPLY["Terraform apply sau khi duyệt plan"]
    APPLY --> EDGE["S3 frontend riêng · CloudFront · ALB nội bộ"]
    APPLY --> API["ECR · ECS service · API Gateway và Lambda Mock Jira"]
    APPLY --> DB["RDS PostgreSQL · Secrets Manager · GitHub OIDC role"]
    EDGE --> SETUP["Lấy URL CloudFront và các Terraform outputs"]
    API --> SETUP
    DB --> SECRETS["Nhập cấu hình và mật khẩu vào Secrets Manager"]
    SETUP --> GITHUB["Cấu hình GitHub variables"]
    SECRETS --> ENABLE["Bật CD sau khi hạ tầng và secrets đã sẵn sàng"]
    GITHUB --> ENABLE
```

ECS khởi tạo với **0 task API**. Lần release đầu tiên chuẩn bị database rồi mới bật API. S3 backend giữ Terraform state riêng với S3 frontend. Checklist bên dưới có các lệnh và biến cần điền.

### 2. Release sau khi push hoặc bấm Run workflow

```mermaid
flowchart TD
    PUSH["Push nhánh w7 hoặc Run workflow"] --> TF["Terraform fmt và validate"]
    PUSH --> TEST["Pytest và 10 ca bảo mật W7"]
    PUSH --> BUILD["Build image ARM64, frontend Vite và Mock Jira ZIP"]
    BUILD --> SMOKE["Docker smoke và test gói Lambda"]
    TF --> GATE{"Tất cả job pass, nhánh w7 và W7_DEPLOY_ENABLED=true?"}
    TEST --> GATE
    SMOKE --> GATE
    GATE -->|Không| STOP["Dừng ở CI"]
    GATE -->|Có| OIDC["GitHub nhận quyền deploy tạm thời qua OIDC"]
    OIDC --> ECR["Push image theo commit SHA và lấy digest cố định từ ECR"]
    ECR --> LAMBDA["Cập nhật ZIP của Mock Jira trên Lambda"]
    LAMBDA --> BOOT["Chạy ECS task chuẩn bị DB một lần bằng image vừa test"]
    BOOT --> CHECKDB{"Jira, schema, dữ liệu tìm kiếm và tài khoản mẫu đã sẵn sàng?"}
    CHECKDB -->|Không| FAIL["Dừng release và xem log"]
    CHECKDB -->|Có| UPDATE["Cập nhật ECS service lên revision mới với 1 task API"]
    UPDATE --> READY{"ECS ổn định, readyz trả ready và session ẩn danh trả 401?"}
    READY -->|Không| FAIL
    READY -->|Có| S3["Upload CSS và JS vào S3 trước, index.html sau"]
    S3 --> CF["Gửi yêu cầu làm mới cache trang chủ CloudFront và kiểm tra URL"]
    CF --> DEMO["Mở link staging để demo"]
```

Job chuẩn bị DB kiểm tra Mock Jira, bật `pgvector`, tạo schema, nạp dữ liệu tìm kiếm và tạo tài khoản mẫu. Job API sau đó chạy độc lập trên Fargate. Các bước build và kiểm tra chạy được mà không cần Terraform apply trong GitHub Actions. Pipeline kiểm tra frontend sau khi gửi yêu cầu làm mới cache CloudFront. [Workflow GitHub](../../.github/workflows/w7.yml) · [Script release](../../deploy/release-fargate.sh) · [Task chuẩn bị DB](../../app/fargate_runtime.py)

### 3. Khi người dùng mở link và đăng nhập

```mermaid
flowchart LR
    U["Trình duyệt"] --> CF["CloudFront HTTPS"]
    CF -->|"Trang, CSS và JS"| S3["S3 private · UI React/Vite"]
    CF -->|"POST /api/auth/sign-in và các API khác"| ALB["ALB nội bộ · bỏ tiền tố /api"]
    ALB -->|"Chuyển tới task khỏe"| ECS["FastAPI trên ECS Fargate"]
    ECS -->|"Tài khoản, phiên, báo cáo và tìm kiếm"| DB["RDS PostgreSQL 16 và pgvector"]
    ECS -->|"Đọc issue khi phân tích sprint"| GW["HTTP API Gateway"]
    GW --> JIRA["Lambda chạy Mock Jira với dữ liệu mẫu"]
    ECS -->|"Tạo câu trả lời hoặc báo cáo"| MODEL["Model API"]
```

CloudFront cache file tĩnh và chuyển tiếp header `Authorization` cho API. FastAPI kiểm tra tài khoản qua bảng `delivery_users` trong RDS. Khi phân tích sprint, FastAPI gọi Mock Jira bằng token dịch vụ và phạm vi project. Task chỉ nhận lưu lượng cổng 8000 từ ALB. RDS chỉ cho security group của task kết nối cổng 5432. [Routing CloudFront](../../infra/staging/cloudfront.tf) · [ALB và mạng](../../infra/staging/main.tf) · [Lưu tài khoản](../../app/auth_store.py)

## Scale trong cấu hình hiện tại

| Thành phần | Hiện tại | Khi tải tăng |
|---|---|---|
| **S3 + CloudFront** | Phục vụ và cache HTML, CSS, JS. | Cache ở điểm phân phối giảm lượt đọc S3. Request API vẫn chuyển thẳng vào backend theo policy hiện tại. [CloudFront caching](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/ConfiguringCaching.html) |
| **FastAPI trên ECS Fargate** | Mỗi release đặt mục tiêu **1 task ARM64, 0.5 vCPU và 1 GiB RAM**. Chưa có policy tăng giảm task theo tải. | Có thể chạy nhiều task FastAPI cùng phiên bản. ALB đưa request vào các task khỏe. Để tự tăng giảm, thêm ECS Service Auto Scaling với giới hạn min/max và metric CPU hoặc số request trên mỗi target. [ECS Service Auto Scaling](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/service-auto-scaling.html) · [ALB cho ECS](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/alb.html) |
| **Mock Jira trên Lambda** | Tự tăng số lượt chạy song song theo request, trong giới hạn concurrency và tốc độ scale của AWS. | Nhiều lượt gọi có thể xử lý đồng thời. Nếu bị throttle, kiểm tra giới hạn Lambda và API Gateway. [Lambda scaling](https://docs.aws.amazon.com/lambda/latest/dg/lambda-concurrency.html) |
| **RDS PostgreSQL** | **1 instance Single-AZ `db.t4g.micro`, 20 GB**. Chưa bật tự tăng dung lượng lưu trữ. | Khi DB quá tải, có thể tăng instance class. Khi cần tự tăng dung lượng, cấu hình ngưỡng storage riêng. Thêm task API sẽ tăng số kết nối vào cùng một RDS. [Thay đổi RDS instance](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Overview.DBInstance.Modifying.html) · [RDS storage autoscaling](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_PIOPS.Autoscaling.html) |

```mermaid
flowchart LR
    CF["CloudFront /api/*"] --> ALB["ALB nội bộ"]
    ALB --> A["Task FastAPI 1"]
    ALB -.-> B["Task FastAPI 2 nếu tăng số task"]
    A --> DB["Cùng RDS PostgreSQL"]
    B --> DB
```

Có thể tăng số task thủ công, nhưng lần release kế tiếp sẽ đặt về **1** vì script đang truyền `--desired-count 1` và kiểm tra `runningCount == 1`. Khi bật autoscaling, cần chỉnh cả bước cập nhật service lẫn bước kiểm tra sau release để dùng số task mục tiêu động. Với dữ liệu nhỏ và demo ngắn, cấu hình vẫn dùng 1 task. Khi test tải, theo dõi độ trễ API, CPU/RAM của ECS và số kết nối RDS trước khi tăng tài nguyên. [Cấu hình ECS và RDS](../../infra/staging/services.tf) · [Lệnh deploy ECS](../../deploy/release-fargate.sh#L53)

## 1. Chuẩn bị trước khi tạo tài nguyên

- [ ] Xác nhận tài khoản cá nhân W7 và Singapore `ap-southeast-1`. Dùng dữ liệu mẫu.
- [ ] Giữ `W7_DEPLOY_ENABLED=false` trong GitHub đến khi đã kiểm tra cấu hình AWS.
- [ ] Dùng Terraform 1.12+, AWS CLI và Python 3. Bắt đầu từ root repo.
- [ ] Tạo backend S3 riêng theo [hướng dẫn remote state](W7_TERRAFORM_REMOTE_STATE.md).
- [ ] Tạo lại `infra/staging/terraform.tfvars` từ file mẫu. Điền account ID và cấu hình OIDC. Nếu cần model riêng cho W4/W6 hoặc đơn giá token, đặt trong `model_options`. Đặt `create_github_oidc_provider=true` nếu account chưa có GitHub OIDC provider.
- [ ] Đọc [dự toán](W7_FARGATE_COST.md) trước khi tạo ALB và RDS.

```bash
export AWS_PROFILE=ttphun AWS_REGION=ap-southeast-1
aws sts get-caller-identity --query Account --output text
aws iam list-open-id-connect-providers --query 'OpenIDConnectProviderList[].Arn' --output table
bash scripts/build_w7_mock_jira.sh
terraform -chdir=infra/staging init -reconfigure -backend-config=backend.hcl
terraform -chdir=infra/staging validate
terraform -chdir=infra/staging plan -out=w7-fargate.tfplan
```

- [ ] Review plan. Lần dựng mới dự kiến tạo một ALB nội bộ, một RDS Single-AZ và một service ECS với desired count bằng 0.
- [ ] Apply plan đã review. ALB và RDS bắt đầu tính phí từ lúc hạ tầng được tạo.

```bash
terraform -chdir=infra/staging apply w7-fargate.tfplan
terraform -chdir=infra/staging output -json runtime_secret_names
```

## Domain riêng cho staging

Nếu DNS của hostname hiện được trả về từ wildcard trỏ tới CloudFront cũ, hãy release và kiểm tra URL CloudFront mặc định trước. Tạo CNAME riêng trỏ đúng distribution W7 và kiểm tra DNS đã cập nhật **trước khi** chạy plan/apply để gắn alias. AWS chặn việc gắn alias nếu kết quả DNS vẫn trỏ sang distribution cũ. [Cách xử lý DNS wildcard khi thêm alias](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/troubleshooting-distributions.html#troubleshoot-incorrectly-configured-dns-record-error)

1. Mở **AWS Certificate Manager ở `us-east-1`** trong cùng tài khoản với CloudFront. Dùng chứng chỉ `ISSUED` có tên bao phủ tất cả hostname muốn thêm. Nếu cần xin chứng chỉ mới, dùng DNS validation, thêm các CNAME mà ACM cung cấp rồi chờ trạng thái `ISSUED`. Ví dụ chứng chỉ `*.example.com` bao phủ `ai.example.com`. Một distribution dùng một chứng chỉ, nên khi muốn giữ cả domain cũ và domain mới, chứng chỉ đó cần bao phủ cả hai. [Yêu cầu TLS của CloudFront](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/cnames-and-https-requirements.html) · [Xác thực DNS trong ACM](https://docs.aws.amazon.com/acm/latest/userguide/dns-validation.html)
2. Thêm các biến dưới đây vào `infra/staging/terraform.tfvars`. Sau đó review Terraform plan và apply theo quy trình ở phần trên. Hostname được gắn vào CloudFront làm **Alternate domain names**. Nếu chính hostname này đã gắn vào một distribution khác, cần kiểm tra và xử lý chỗ gắn hiện tại trước. [CloudFront alternate domains](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/CNAMEs.html)

```hcl
staging_domains         = ["ai.example.com", "demo.example.net"]
staging_certificate_arn = "arn:aws:acm:us-east-1:000000000000:certificate/01234567-89ab-cdef-0123-456789abcdef"
```

3. Chờ CloudFront ở trạng thái **Deployed**, rồi lấy DNS target và trỏ từng hostname về đó. Subdomain có thể dùng **CNAME**. Với domain gốc, dùng **Alias A/AAAA** nếu quản lý DNS trong Route 53, hoặc tính năng tương đương của DNS provider. [Route 53 với CloudFront](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/routing-to-cloudfront-distribution.html)

```bash
terraform -chdir=infra/staging output -raw cloudfront_dns_target
terraform -chdir=infra/staging output -json staging_custom_urls
```

4. Sau khi DNS cập nhật, mở HTTPS trên hostname mới và kiểm tra form đăng nhập. Sau khi release ứng dụng, kiểm tra thêm `/api/readyz`. Pipeline dùng hostname CloudFront mặc định để kiểm tra readiness. Domain riêng phục vụ cả UI và `/api/*` trên cùng hostname.

## 2. Cấu hình Secrets Manager

- [ ] Tạo ba file JSON trong thư mục riêng ngoài repo. Dùng giá trị secret thực tế và quyền đọc giới hạn cho chủ file. Cùng một token Jira được AWS cấp cho ECS và Lambda. Mật khẩu seed dùng để đăng nhập hai tài khoản mẫu `phung` và `phu`.

| Secret | Nội dung JSON |
|---|---|
| `delivery-w7-fargate/app` | `OPENAI_API_KEY`, `OPENAI_BASE_URL` qua HTTPS, `OPENAI_MODEL`, `POSTGRES_PASSWORD` riêng của ứng dụng và `W7_ACCOUNTS_JSON` dạng chuỗi chứa mảng token hash. Dùng chuỗi `[]` nếu chỉ đăng nhập username/password. |
| `delivery-w7-fargate/jira` | `token` là chuỗi ngẫu nhiên dùng giữa các service. |
| `delivery-w7-fargate/seed` | `password` dài tối thiểu 12 ký tự dành cho hai tài khoản mẫu. Thay secret này sau lần seed đầu sẽ không đổi mật khẩu của tài khoản đã có. |

```bash
aws secretsmanager put-secret-value --secret-id delivery-w7-fargate/app --secret-string file:///path/to/private/app.json
aws secretsmanager put-secret-value --secret-id delivery-w7-fargate/jira --secret-string file:///path/to/private/jira.json
aws secretsmanager put-secret-value --secret-id delivery-w7-fargate/seed --secret-string file:///path/to/private/seed.json
```

## 3. Release qua GitHub Actions

- [ ] Đặt GitHub repository variable `W7_GITHUB_ROLE_ARN` bằng Terraform output `github_role_arn`.
- [ ] Đặt `W7_RELEASE_CONFIG` bằng JSON gọn từ output `release_config`. JSON chỉ chứa định danh hạ tầng.
- [ ] Bật `W7_DEPLOY_ENABLED=true` trong thời gian review, rồi chạy workflow trên nhánh `w7`. Push mới vào nhánh này cũng chạy release khi biến đang bật.

```bash
terraform -chdir=infra/staging output -raw github_role_arn
terraform -chdir=infra/staging output -json release_config | jq -c .
terraform -chdir=infra/staging output -raw staging_url
```

Job release xác thực bằng GitHub OIDC, cập nhật Mock Jira Lambda, đẩy image có digest cố định lên ECR, chạy ECS task chuẩn bị DB rồi cập nhật ECS service. Sau đó pipeline đợi ECS ổn định, kiểm tra `/api/readyz`, xác nhận `/api/session` từ chối phiên chưa đăng nhập, và publish frontend.

- [ ] Kiểm tra trang đăng nhập CloudFront, hỏi đáp F01 có nguồn, phân tích F02 gọi Jira, tạo báo cáo và duyệt F03/F04. Ghi lại staging URL, pipeline, request ID và báo cáo security.
- [ ] Kiểm tra task CPU/RAM và log của API khi thử tạo báo cáo. Theo dõi thời gian phản hồi và điều chỉnh cấu hình dựa trên số đo.

## 4. Dừng cuối đợt review

- [ ] Tắt `W7_DEPLOY_ENABLED` để lần push sau không khởi động lại API.
- [ ] Dùng cùng backend để review destroy plan. Chỉ destroy khi đã hoàn tất demo và xác nhận có thể xóa dữ liệu mẫu.
- [ ] Xác minh ECS, ALB, RDS và CloudFront W7 đã được xóa. RDS được cấu hình không tạo snapshot cuối cho đợt demo ngắn. Bucket state riêng được xử lý theo chính sách lưu của team.

```bash
terraform -chdir=infra/staging plan -destroy -out=w7-fargate-destroy.tfplan
terraform -chdir=infra/staging apply w7-fargate-destroy.tfplan
```
