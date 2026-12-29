terraform {
  required_version = ">= 1.12, < 2.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

variable "aws_account_id" { type = string }
variable "aws_region" {
  type    = string
  default = "ap-southeast-1"
}

provider "aws" {
  region              = var.aws_region
  allowed_account_ids = [var.aws_account_id]
}

# Bootstrap giữ state bucket ngoài lifecycle của EC2 staging.
resource "aws_s3_bucket" "state" {
  bucket = "delivery-w7-state-${var.aws_account_id}-${var.aws_region}"
  lifecycle { prevent_destroy = true }
  tags = { Project = "ai-delivery-assistant", Environment = "w7-staging" }
}

resource "aws_s3_bucket_public_access_block" "state" {
  bucket                  = aws_s3_bucket.state.id
  block_public_acls       = true
  ignore_public_acls      = true
  block_public_policy     = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_versioning" "state" {
  bucket = aws_s3_bucket.state.id
  versioning_configuration { status = "Enabled" }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "state" {
  bucket = aws_s3_bucket.state.id
  rule {
    apply_server_side_encryption_by_default { sse_algorithm = "AES256" }
  }
}

output "bucket" {
  value = aws_s3_bucket.state.bucket
}
