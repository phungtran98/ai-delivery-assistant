output "staging_url" {
  description = "Default CloudFront HTTPS link used for staging readiness."
  value       = "https://${aws_cloudfront_distribution.staging.domain_name}"
}

output "cloudfront_dns_target" {
  description = "CloudFront hostname for DNS CNAME or Alias records."
  value       = aws_cloudfront_distribution.staging.domain_name
}

output "staging_custom_urls" {
  description = "Custom HTTPS URLs configured on this distribution."
  value       = [for hostname in sort(tolist(var.staging_domains)) : "https://${hostname}"]
}

output "github_role_arn" {
  description = "GitHub repository variable W7_GITHUB_ROLE_ARN."
  value       = aws_iam_role.github.arn
}

output "release_config" {
  description = "GitHub repository variable W7_RELEASE_CONFIG. Contains identifiers only."
  value = {
    region             = var.aws_region
    db_resource_id     = aws_db_instance.staging.resource_id
    repository         = aws_ecr_repository.api.name
    registry           = split("/", aws_ecr_repository.api.repository_url)[0]
    cluster            = aws_ecs_cluster.staging.name
    service            = aws_ecs_service.api.name
    api_template       = aws_ecs_task_definition.release["api"].arn
    bootstrap_template = aws_ecs_task_definition.release["bootstrap"].arn
    network = {
      awsvpcConfiguration = {
        subnets        = aws_subnet.tasks[*].id
        securityGroups = [aws_security_group.tasks.id]
        assignPublicIp = "ENABLED"
      }
    }
    jira_function  = aws_lambda_function.jira.function_name
    web_bucket     = aws_s3_bucket.frontend.bucket
    release_bucket = aws_s3_bucket.releases.bucket
    distribution   = aws_cloudfront_distribution.staging.id
    url            = "https://${aws_cloudfront_distribution.staging.domain_name}"
  }
}

output "runtime_secret_names" {
  description = "Populate these three Secrets Manager secrets before enabling CD."
  value       = { for key, secret in aws_secretsmanager_secret.settings : key => secret.name }
}
