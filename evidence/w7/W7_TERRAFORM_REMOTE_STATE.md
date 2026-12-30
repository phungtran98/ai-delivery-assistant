# Terraform remote state cho W7 Fargate

State dùng bucket S3 riêng với versioning và S3 lockfile. Bucket này được tạo độc lập và tồn tại qua các lần dựng hoặc huỷ workload. GitHub Actions dùng quyền release ứng dụng. Terraform plan và apply do người vận hành chạy với đúng backend.

## Tạo backend lần đầu

```bash
export AWS_PROFILE=ttphun AWS_REGION=ap-southeast-1
w7_account_id=$(aws sts get-caller-identity --query Account --output text)
w7_state_bucket="delivery-w7-fargate-tfstate-$w7_account_id"

aws s3api create-bucket --bucket "$w7_state_bucket" --region "$AWS_REGION" \
  --create-bucket-configuration "LocationConstraint=$AWS_REGION"
aws s3api put-public-access-block --bucket "$w7_state_bucket" \
  --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
aws s3api put-bucket-versioning --bucket "$w7_state_bucket" --versioning-configuration Status=Enabled
aws s3api put-bucket-encryption --bucket "$w7_state_bucket" \
  --server-side-encryption-configuration '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}'

cp infra/staging/backend.hcl.example infra/staging/backend.hcl
# Thay 000000000000 trong backend.hcl bằng account ID đã kiểm tra, rồi chạy init.
terraform -chdir=infra/staging init -reconfigure -backend-config=backend.hcl
```

Object key là `w7/fargate/terraform.tfstate`. Dùng backend mới cho stack Fargate. State của lần triển khai trước chỉ giữ làm bản lưu lịch sử. Nếu bucket staging mới đã tồn tại, xác nhận quyền sở hữu, cấu hình bảo vệ và key đang dùng trước khi chạy lại lệnh.

Quyền tối thiểu của người chạy Terraform gồm quyền list scope prefix state, đọc/ghi file state và đọc/ghi/xóa file `.tflock`. Giữ `backend.hcl`, `terraform.tfvars`, plan và state ngoài Git.

Dùng `terraform init -backend=false` cho kiểm tra cú pháp trong CI. Các thao tác hạ tầng dùng `init -backend-config=backend.hcl`. Khi kết thúc demo, destroy workload trước. Nếu cần xóa bucket backend riêng, lưu bản state theo quy trình của team và xử lý cả các version của bucket sau khi xác nhận không còn tài nguyên được quản lý.
