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
  value = var.staging_hostname == "" ? null : "https://${var.staging_hostname}"
}
