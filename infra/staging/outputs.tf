output "github_role_arn" {
  value = aws_iam_role.github.arn
}

output "ecr_repository" {
  value = aws_ecr_repository.app.name
}

output "instance_id" {
  value = aws_instance.app.id
}

output "ssm_document" {
  value = aws_ssm_document.release.name
}

output "public_ipv4" {
  value = aws_instance.app.public_ip
}

output "staging_url" {
  value = var.staging_public_ipv4 != "" ? "https://${var.staging_public_ipv4}" : (
    var.staging_hostname == "" ? null : "https://${var.staging_hostname}"
  )
}

output "public_ip_proxy_ssm_document" {
  value = try(aws_ssm_document.public_ip_proxy[0].name, null)
}

output "cloudfront_distribution_id" {
  value = try(aws_cloudfront_distribution.w7[0].id, null)
}

output "cloudfront_domain_name" {
  value = try(aws_cloudfront_distribution.w7[0].domain_name, null)
}

output "w7_dns_cname_target" {
  description = "Tạo CNAME cụ thể cho staging_hostname → giá trị này (ghi đè wildcard luckydraw)."
  value       = try(aws_cloudfront_distribution.w7[0].domain_name, null)
}

output "terraform_state_bucket" {
  value = aws_s3_bucket.terraform_state.id
}

output "terraform_lock_table" {
  value = aws_dynamodb_table.terraform_lock.name
}
