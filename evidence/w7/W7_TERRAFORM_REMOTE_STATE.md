# Terraform remote state (S3) cho W7 staging

Mục tiêu: **state** (bản đồ EC2, VPC, ECR đã tạo) nằm trên **S3**, không chỉ file local — tránh mất file → `terraform plan` tưởng phải **tạo lại** toàn bộ hạ tầng.

**Không** liên quan job GitHub **deploy app** (`release.sh` vẫn chạy mỗi push `w7` khi CD bật). Remote state chỉ bảo vệ **thay đổi Terraform infra**.

## Tài nguyên mới trong code

| Resource | Tên |
|----------|-----|
| S3 bucket | `delivery-w7-staging-tfstate-<AWS_ACCOUNT_ID>` |
| DynamoDB lock | `delivery-w7-staging-tflock` |
| Object key | `w7/staging/terraform.tfstate` |

Khai báo backend: `backend "s3" {}` trong [`infra/staging/main.tf`](../../infra/staging/main.tf) + file cấu hình [`backend.hcl.example`](../../infra/staging/backend.hcl.example).

---

## Lần đầu (đã có EC2 từ state **local**)

Chạy trên máy có `terraform.tfvars` và file `infra/staging/terraform.tfstate` cũ.

### Bước 1 — Tạo bucket + bảng lock (vẫn dùng state local)

```bash
export AWS_PROFILE=ttphun   # profile của bạn
cd infra/staging
terraform init -backend=false
terraform apply -target=aws_s3_bucket.terraform_state \
  -target=aws_s3_bucket_public_access_block.terraform_state \
  -target=aws_s3_bucket_versioning.terraform_state \
  -target=aws_s3_bucket_server_side_encryption_configuration.terraform_state \
  -target=aws_dynamodb_table.terraform_lock
```

Ghi output `terraform_state_bucket` và `terraform_lock_table` (hoặc theo quy tắc tên ở trên).

### Bước 2 — Chuyển state lên S3

```bash
cp backend.hcl.example backend.hcl
# Sửa bucket = delivery-w7-staging-tfstate-<12-chữ-số-account>
terraform init -backend-config=backend.hcl -migrate-state
# Xác nhận migrate khi được hỏi
```

### Bước 3 — Apply IAM GitHub (quyền đọc/ghi state) nếu đổi `iam.tf`

```bash
terraform plan
terraform apply
```

Sao lưu file `terraform.tfstate` local cũ vào nơi an toàn rồi có thể xóa trên máy (state chính đã ở S3).

### Bước 4 (tuỳ chọn) — CI plan dùng cùng state

Trên GitHub repository variables:

- `W7_TF_STATE_BUCKET` = tên bucket bước 1  
- `W7_TF_LOCK_TABLE` = `delivery-w7-staging-tflock` (mặc định workflow)  
- `W7_TERRAFORM_PLAN_ENABLED=true` (+ `W7_AWS_ACCOUNT_ID`, OIDC như deploy)

Role GitHub đã được cấp `s3` + `dynamodb` lock trên bucket state trong [`iam.tf`](../../infra/staging/iam.tf). `terraform plan` trên AWS vẫn có thể thiếu quyền **đọc EC2/VPC** — khi đó plan đầy đủ vẫn chạy **local** sau `init -backend-config=backend.hcl`.

---

## Setup mới (chưa từng apply)

1. `cp terraform.tfvars.example terraform.tfvars` và `backend.hcl.example backend.hcl` (sửa account).  
2. `terraform init -backend-config=backend.hcl` → sẽ lỗi nếu bucket chưa tồn tại.  
3. `terraform init -backend=false` → `apply` (tạo mọi thứ kể cả bucket) → `init -backend-config=backend.hcl -migrate-state`.

Hoặc làm targeted apply bucket như bước 1 ở trên rồi migrate.

---

## Kiểm tra

```bash
aws s3 ls s3://delivery-w7-staging-tfstate-<ACCOUNT_ID>/w7/staging/
terraform plan   # sau init với backend.hcl — should show 0 to add nếu infra đã khớp
```

---

## Liên kết

- [W7_DEPLOY_STEP_BY_STEP.md](W7_DEPLOY_STEP_BY_STEP.md) — bước apply/plan tổng thể  
- [W7_WORKFLOW_GUIDE.md](W7_WORKFLOW_GUIDE.md) — CI job 01–02