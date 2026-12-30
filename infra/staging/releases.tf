# Keep deployment packages apart from the website origin and Terraform state.
resource "aws_s3_bucket" "releases" {
  bucket        = "${local.name}-releases-${var.aws_account_id}"
  force_destroy = true
}

resource "aws_s3_bucket_public_access_block" "releases" {
  bucket                  = aws_s3_bucket.releases.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
