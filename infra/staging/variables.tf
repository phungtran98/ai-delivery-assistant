variable "aws_region" {
  type        = string
  description = "AWS region for the W7 demo."
  default     = "ap-southeast-1"
}

variable "aws_account_id" {
  type        = string
  description = "Account guard for the AWS provider."
  validation {
    condition     = can(regex("^[0-9]{12}$", var.aws_account_id))
    error_message = "Provide a 12-digit AWS account ID."
  }
}

variable "github_oidc_repository_claim" {
  type        = string
  description = "Exact GitHub owner/repository claim for the deploy branch, including IDs if enabled."
  default     = "phungtran98@58502837/ai-delivery-assistant@1452863869"
}

variable "deploy_branch" {
  type        = string
  description = "Branch allowed to assume the GitHub deployment role."
  default     = "w7"
}

variable "create_github_oidc_provider" {
  type        = bool
  description = "Create the account-level GitHub OIDC provider if it does not already exist."
  default     = false
}

variable "model_options" {
  type        = map(string)
  description = "Optional non-secret model IDs and token prices used by the application."
  default     = {}
  validation {
    condition = alltrue([
      for option in keys(var.model_options) : contains([
        "W4_MODEL", "W6_MODEL", "EMBEDDING_MODEL", "EMBEDDING_USD_PER_1M",
        "LLM_INPUT_USD_PER_1M", "LLM_OUTPUT_USD_PER_1M",
      ], option)
    ])
    error_message = "Use only supported optional model names and prices."
  }
}

variable "staging_domains" {
  type        = set(string)
  description = "Optional CloudFront hostnames, such as ai.example.com."
  default     = []
  nullable    = false
  validation {
    condition = alltrue([
      for hostname in var.staging_domains :
      length(hostname) <= 253 && can(regex("^([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\\.)+[a-z]([a-z0-9-]{0,61}[a-z0-9])?$", hostname))
    ])
    error_message = "Use lowercase hostnames without a scheme, port, path, trailing dot, or wildcard."
  }
}

variable "staging_certificate_arn" {
  type        = string
  description = "Issued ACM certificate in us-east-1 covering every staging domain."
  default     = null
}
