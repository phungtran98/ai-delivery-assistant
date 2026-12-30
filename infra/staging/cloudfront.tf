# W7 qua CloudFront (Hướng A): distribution riêng, TLS tại edge, origin HTTP :80 trên EC2.
locals {
  cloudfront_w7 = var.staging_hostname != "" && var.staging_edge == "cloudfront"
}

data "aws_ec2_managed_prefix_list" "cloudfront_origin" {
  count = local.cloudfront_w7 ? 1 : 0
  name  = "com.amazonaws.global.cloudfront.origin-facing"
}

resource "aws_vpc_security_group_ingress_rule" "cloudfront_http" {
  count             = local.cloudfront_w7 ? 1 : 0
  security_group_id = aws_security_group.app.id
  prefix_list_id    = data.aws_ec2_managed_prefix_list.cloudfront_origin[0].id
  from_port         = 80
  to_port           = 80
  ip_protocol       = "tcp"
  description       = "CloudFront origin to W7 HTTP proxy"
}

resource "aws_cloudfront_distribution" "w7" {
  count               = local.cloudfront_w7 ? 1 : 0
  enabled             = true
  comment             = "W7 Delivery Assistant staging (${var.staging_hostname})"
  aliases             = [var.staging_hostname]
  default_root_object = ""
  http_version        = "http2and3"
  is_ipv6_enabled     = true
  price_class         = "PriceClass_100"
  origin {
    domain_name = aws_instance.app.public_ip
    origin_id   = "delivery-w7-ec2"
    custom_origin_config {
      http_port                = 80
      https_port               = 443
      origin_protocol_policy   = "http-only"
      origin_ssl_protocols     = ["TLSv1.2"]
      origin_read_timeout      = 60
      origin_keepalive_timeout = 5
    }
  }
  default_cache_behavior {
    target_origin_id         = "delivery-w7-ec2"
    viewer_protocol_policy   = "redirect-to-https"
    allowed_methods          = ["DELETE", "GET", "HEAD", "OPTIONS", "PATCH", "POST", "PUT"]
    cached_methods           = ["GET", "HEAD"]
    compress                 = true
    cache_policy_id          = "4135ea2d-6df8-44a3-9df3-4b0a3189bfd0" # Managed-CachingDisabled
    origin_request_policy_id = "216adef6-5c7f-47e4-b989-5492eafa07d3" # Managed-AllViewer
  }
  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }
  viewer_certificate {
    acm_certificate_arn      = var.cloudfront_acm_certificate_arn
    ssl_support_method       = "sni-only"
    minimum_protocol_version = "TLSv1.2_2021"
  }
  lifecycle {
    precondition {
      condition     = var.cloudfront_acm_certificate_arn != ""
      error_message = "Set cloudfront_acm_certificate_arn (ACM in us-east-1) when staging_edge is cloudfront."
    }
  }
}