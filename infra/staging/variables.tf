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

variable "github_oidc_repository_claim" {
  type        = string
  description = "GitHub OIDC repository claim với ID bất biến theo dạng owner@id/repo@id. Để null nếu repo dùng định dạng cũ."
  default     = "phungtran98@58502837/ai-delivery-assistant@1452863869"
  validation {
    condition     = var.github_oidc_repository_claim == null ? true : can(regex("^[A-Za-z0-9_.-]+@[0-9]+/[A-Za-z0-9_.-]+@[0-9]+$", var.github_oidc_repository_claim))
    error_message = "Use the immutable GitHub owner@id/repo@id format or null for legacy subjects."
  }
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

variable "staging_public_ipv4" {
  type        = string
  description = "IP public hiện tại của EC2 nếu bật HTTPS trực tiếp bằng IP. Để trống khi dùng SSM hoặc hostname."
  default     = ""
  validation {
    condition = var.staging_public_ipv4 == "" || (
      var.staging_hostname == "" &&
      can(regex("^[0-9]{1,3}(\\.[0-9]{1,3}){3}$", var.staging_public_ipv4)) &&
      can(cidrnetmask("${var.staging_public_ipv4}/32"))
    )
    error_message = "Use an IPv4 address for direct HTTPS and leave staging_hostname empty."
  }
}

variable "staging_edge" {
  type        = string
  description = "TLS công khai: ec2 (Caddy LE trên EC2) hoặc cloudfront (distribution riêng, origin HTTP :80). Để trống nếu không dùng hostname."
  default     = ""
  validation {
    condition     = contains(["", "ec2", "cloudfront"], var.staging_edge)
    error_message = "Use staging_edge ec2, cloudfront, or leave empty."
  }
  validation {
    condition     = var.staging_edge == "" || var.staging_hostname != ""
    error_message = "Set staging_hostname when staging_edge is ec2 or cloudfront."
  }
  validation {
    condition     = var.staging_edge != "cloudfront" || var.staging_public_ipv4 == ""
    error_message = "Use either cloudfront+hostname or staging_public_ipv4, not both."
  }
}

variable "cloudfront_acm_certificate_arn" {
  type        = string
  description = "ACM certificate ARN in us-east-1 (wildcard hoặc FQDN staging). Bắt buộc khi staging_edge=cloudfront."
  default     = ""
}

variable "ebs_data_gib" {
  type        = number
  description = "Dung lượng volume gp3 riêng cho PostgreSQL."
  default     = 4
}
