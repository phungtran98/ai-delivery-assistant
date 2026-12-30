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
    SETUP --> GITHUB["Cấu hình GitHub Environment và variables"]
    SECRETS --> ENABLE["Bật CD sau khi hạ tầng và secrets đã sẵn sàng"]
    GITHUB --> ENABLE
```

ECS khởi tạo với **0 task API**. Lần release đầu tiên chuẩn bị database rồi mới bật API. S3 backend giữ Terraform state riêng với S3 frontend. Checklist bên dưới có các lệnh và biến cần điền.

### 2. Phát hành theo tag và rollback

```mermaid
flowchart TD
    PR["Pull request vào w7"] --> CI["Terraform validate, test Python, build và smoke"]
    TAG["Push tag w7-v* từ w7"] --> TEST["Terraform validate, test Python, build và smoke"]
    TEST --> STORE["Push API image lên ECR, lưu ZIP, frontend và metadata vào S3 release"]
    STORE --> SHIP["Cập nhật Lambda, bootstrap DB, rollout ECS, publish S3 và làm mới CloudFront"]
    SHIP --> GOOD["Kiểm chứng và ghi release.json"]
    ROLLBACK["Chạy W7 rollback staging với release_tag"] --> OLD["Kiểm tra release.json, checksum, image và schema DB"]
    GOOD -.-> OLD
    OLD --> RESTORE["Khôi phục ZIP Lambda, ECS task revision và frontend đã lưu"]
    RESTORE --> CHECK["Kiểm tra Jira chỉ đọc, readiness và frontend"]
```

Bootstrap của lần release có thể chuẩn bị PostgreSQL, ghi schema, nạp dữ liệu tìm kiếm và seed tài khoản mẫu. Workflow rollback chỉ dùng artifact đã phát hành và chạy kiểm tra Jira chỉ đọc. [Workflow phát hành](../../.github/workflows/w7.yml) · [Workflow rollback](../../.github/workflows/w7-rollback.yml) · [Script](../../deploy/release-fargate.sh)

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

Có thể tăng số task thủ công, nhưng lần release kế tiếp sẽ đặt về **1** vì script đang truyền `--desired-count 1` và kiểm tra `runningCount == 1`. Khi bật autoscaling, cần chỉnh cả bước cập nhật service lẫn bước kiểm tra sau release để dùng số task mục tiêu động. Với dữ liệu nhỏ và demo ngắn, cấu hình vẫn dùng 1 task. Khi test tải, theo dõi độ trễ API, CPU/RAM của ECS và số kết nối RDS trước khi tăng tài nguyên. [Cấu hình ECS và RDS](../../infra/staging/services.tf) · [Lệnh deploy ECS](../../deploy/release-fargate.sh)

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

## 3. Phát hành và rollback qua GitHub Actions

### Cấu hình một lần

1. Tắt **W7_DEPLOY_ENABLED** trong quá trình chuyển sang phát hành theo tag. Review Terraform plan rồi apply để thêm bucket release riêng và cập nhật role OIDC.
2. Tạo GitHub Environment **w7-staging**. Giới hạn deployment ở tag **w7-v*** và nhánh mặc định dùng để chạy rollback. Dùng ruleset cho tag release để kiểm soát người được phép tạo tag và chặn sửa hoặc xóa tag đã phát hành.
3. Đưa workflow [w7-rollback.yml](../../.github/workflows/w7-rollback.yml) lên nhánh mặc định để GitHub hiển thị **Run workflow**. Workflow rollback lấy script triển khai từ nhánh **w7**. Cả hai job dùng cùng environment và nhóm concurrency.
4. Cập nhật repository variables **W7_GITHUB_ROLE_ARN** và **W7_RELEASE_CONFIG** từ Terraform outputs mới. Bật **W7_DEPLOY_ENABLED=true** khi staging đã sẵn sàng.

```bash
terraform -chdir=infra/staging output -raw github_role_arn
terraform -chdir=infra/staging output -json release_config | jq -c .
terraform -chdir=infra/staging output -raw staging_url
```

### Phát hành một phiên bản

Pull request vào **w7** chạy CI. Push trực tiếp lên **w7** cập nhật Git. Để phát hành, tạo một tag mới từ commit đã có trên remote **w7** rồi push tag. Ví dụ sau tạo **w7-v1** từ commit đã push của nhánh **w7**.

```bash
git fetch origin w7
git tag -a w7-v1 origin/w7 -m "W7 release v1"
git push origin refs/tags/w7-v1
```

GitHub Actions kiểm tra Terraform, chạy regression và các ca security, build và smoke-test ARM64, frontend Vite và Lambda ZIP. Job deploy xác thực tag và commit thuộc **w7**, lấy image digest từ ECR và lưu gói ở **releases/<tag>/bundle.tar.gz** trong bucket release. Workflow kiểm tra Lambda ZIP, readiness và auth của API, rồi so nội dung frontend qua CloudFront với artifact đã lưu. Sau khi mọi bước thành công, nó ghi **releases/<tag>/release.json** và cập nhật **state/live.json**.

Khi rerun một release chưa hoàn tất, job dùng lại gói đã lưu nếu có. Khi tag đã có manifest thành công, workflow rollback là đường chạy lại đúng phiên bản đó. Artifact GitHub dùng để chuyển file giữa các job trong lần release. S3 release và ECR giữ bản dùng cho rollback trong thời gian stack W7 còn tồn tại.

### Khôi phục ứng dụng khi có lỗi

1. Xác định tag từng hoạt động tốt từ lần release thành công. Kiểm tra **state/live.json** nếu cần đối chiếu bản được xác minh gần nhất.
2. Vào **Actions → W7 rollback staging → Run workflow**. Chọn nhánh mặc định và nhập tag, ví dụ **release_tag=w7-v1**.
3. Workflow đối chiếu manifest, checksum gói, image digest ECR, task definition ECS và trạng thái bootstrap của RDS trước khi thay đổi ứng dụng. Workflow dùng lại đúng ZIP Lambda, revision ECS và frontend đã lưu. Sau khi thay ZIP, một task ECS chạy kiểm tra Jira chỉ đọc. Workflow xác minh readiness, auth và bytes của frontend sau khi CloudFront hoàn tất invalidation.
4. Đối chiếu phần tóm tắt GitHub Actions với **release.json**. Đăng nhập và mở một báo cáo mẫu để xác nhận nghiệp vụ.

Rollback ứng dụng dùng lại database hiện tại. Nếu bootstrap của lần triển khai gần nhất còn ở trạng thái **pending**, RDS đã được thay, hoặc fingerprint của schema khác bản muốn khôi phục, workflow sẽ dừng ở bước kiểm tra. Kiểm tra schema và khôi phục theo quy trình database riêng, hoặc phát hành bản sửa tương thích. Nếu triển khai bị ngắt giữa Lambda, ECS và frontend, các thành phần có thể đang khác phiên bản. Xem log job, chọn tag đã nghiệm thu và chạy rollback khi điều kiện DB cho phép.

Lượt nghiệm thu đầu tiên cần hai tag staging. Phát hành **w7-v1**, phát hành **w7-v2**, rồi rollback về **w7-v1** và đối chiếu image digest, Lambda ZIP và frontend với manifest của **w7-v1**.

## 4. Dừng cuối đợt review

- [ ] Tắt `W7_DEPLOY_ENABLED` để tag mới hoặc lệnh rollback không khởi động lại API.
- [ ] Dùng cùng backend để review destroy plan. Chỉ destroy khi đã hoàn tất demo và xác nhận có thể xóa dữ liệu mẫu.
- [ ] Xác minh ECS, ALB, RDS và CloudFront W7 đã được xóa. RDS được cấu hình không tạo snapshot cuối cho đợt demo ngắn. Destroy stack cũng dọn bucket release và ECR của W7. Giữ bản sao artifact cần thiết trước khi dọn. Bucket state riêng được xử lý theo chính sách lưu của team.

```bash
terraform -chdir=infra/staging plan -destroy -out=w7-fargate-destroy.tfplan
terraform -chdir=infra/staging apply w7-fargate-destroy.tfplan
```
