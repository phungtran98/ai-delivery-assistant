variable "aws_region" {
  type        = string
  description = "Vùng AWS của staging, mặc định Singapore."
  default     = "ap-southeast-1"
}

variable "aws_account_id" {
  type        = string
  description = "ID tài khoản đích. AWS provider từ chối tài khoản khác."
  validation {
    condition     = can(regex("^[0-9]{12}$", var.aws_account_id))
    error_message = "Provide a 12-digit AWS account ID."
  }
}

variable "github_repository" {
  type        = string
  description = "Repository GitHub được quyền assume role deploy."
  default     = "phungtran98/ai-delivery-assistant"
}

variable "deploy_branch" {
  type        = string
  description = "Nhánh GitHub khớp điều kiện sub của OIDC."
  default     = "w7"
}

variable "create_github_oidc_provider" {
  type        = bool
  description = "Bật nếu account chưa có GitHub OIDC provider. Account có provider dùng lại ARN hiện tại."
  default     = false
}

variable "instance_type" {
  type        = string
  description = "Instance ARM64 staging. Dùng t4g.small nếu còn giờ trial."
  default     = "t4g.small"
  validation {
    condition     = can(regex("^t4g\\.[a-z0-9]+$", var.instance_type))
    error_message = "Select a burstable ARM64 t4g instance."
  }
}

variable "staging_hostname" {
  type        = string
  description = "Hostname HTTPS. Để trống khi kiểm tra riêng qua SSM."
  default     = ""
  validation {
    condition     = var.staging_hostname == "" || can(regex("^[a-z0-9]([a-z0-9.-]*[a-z0-9])?\\.[a-z]{2,63}$", var.staging_hostname))
    error_message = "Use a DNS hostname without scheme, path, or port."
  }
}

variable "ebs_data_gib" {
  type        = number
  description = "Dung lượng volume gp3 riêng cho PostgreSQL."
  default     = 4
}
