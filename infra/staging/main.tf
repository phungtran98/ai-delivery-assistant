terraform {
  required_version = ">= 1.12, < 2.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
  # W7 được quản lý từ một máy. Terraform dùng state local mặc định.
}

provider "aws" {
  region              = var.aws_region
  allowed_account_ids = [var.aws_account_id]
  default_tags {
    tags = { Project = "ai-delivery-assistant", Environment = "w7-staging" }
  }
}

data "aws_availability_zones" "available" {
  state = "available"
  filter {
    name   = "zone-type"
    values = ["availability-zone"]
  }
}

data "aws_ssm_parameter" "ami" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-arm64"
}

locals {
  name             = "delivery-w7-staging"
  parameter_prefix = "/delivery/w7"
  registry         = "${var.aws_account_id}.dkr.ecr.${var.aws_region}.amazonaws.com"
}

resource "aws_vpc" "staging" {
  cidr_block           = "10.79.0.0/24"
  enable_dns_support   = true
  enable_dns_hostnames = true
  tags                 = { Name = local.name }
}

resource "aws_subnet" "public" {
  vpc_id            = aws_vpc.staging.id
  cidr_block        = "10.79.0.0/26"
  availability_zone = sort(data.aws_availability_zones.available.names)[0]
  tags              = { Name = local.name }
}

resource "aws_internet_gateway" "staging" {
  vpc_id = aws_vpc.staging.id
}

resource "aws_route_table" "public" {
  vpc_id = aws_vpc.staging.id
  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.staging.id
  }
}

resource "aws_route_table_association" "public" {
  subnet_id      = aws_subnet.public.id
  route_table_id = aws_route_table.public.id
}

resource "aws_security_group" "app" {
  name        = local.name
  description = "HTTP/S for the configured hostname; SSM for administration."
  vpc_id      = aws_vpc.staging.id
}

resource "aws_vpc_security_group_ingress_rule" "web" {
  for_each          = var.staging_hostname == "" && var.staging_public_ipv4 == "" ? toset([]) : toset(["80", "443"])
  security_group_id = aws_security_group.app.id
  cidr_ipv4         = "0.0.0.0/0"
  from_port         = tonumber(each.key)
  to_port           = tonumber(each.key)
  ip_protocol       = "tcp"
  description       = each.key == "443" ? "HTTPS for the staging demo" : "HTTP redirect and ACME validation"
}

resource "aws_vpc_security_group_egress_rule" "https" {
  security_group_id = aws_security_group.app.id
  cidr_ipv4         = "0.0.0.0/0"
  from_port         = 443
  to_port           = 443
  ip_protocol       = "tcp"
  description       = "AWS services, image registry, and approved model endpoint"
}

resource "aws_ecr_repository" "app" {
  name                 = local.name
  image_tag_mutability = "IMMUTABLE"
  image_scanning_configuration {
    scan_on_push = true
  }
}

resource "aws_ecr_lifecycle_policy" "app" {
  repository = aws_ecr_repository.app.name
  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "Retain recent release images for rollback"
      selection    = { tagStatus = "any", countType = "imageCountMoreThan", countNumber = 10 }
      action       = { type = "expire" }
    }]
  })
}

resource "aws_ebs_volume" "data" {
  availability_zone = aws_subnet.public.availability_zone
  encrypted         = true
  size              = var.ebs_data_gib
  type              = "gp3"
  tags              = { Name = "${local.name}-data" }
}

resource "aws_instance" "app" {
  ami                         = data.aws_ssm_parameter.ami.value
  instance_type               = var.instance_type
  subnet_id                   = aws_subnet.public.id
  vpc_security_group_ids      = [aws_security_group.app.id]
  associate_public_ip_address = true
  iam_instance_profile        = aws_iam_instance_profile.app.name
  user_data_replace_on_change = true
  credit_specification { cpu_credits = "standard" }
  metadata_options {
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }
  root_block_device {
    encrypted   = true
    volume_type = "gp3"
    volume_size = 12
  }
  # Cloud-init chỉ chứa cấu hình hạ tầng và code bootstrap, không đọc secret vào state.
  user_data = "#cloud-config\n${yamlencode({
    write_files = [
      { path = "/opt/delivery-w7/compose.yml", permissions = "0644", encoding = "b64", content = filebase64("${path.module}/../../compose.staging.yml") },
      { path = "/opt/delivery-w7/release.sh", permissions = "0755", encoding = "b64", content = filebase64("${path.module}/../../deploy/release.sh") },
      { path = "/opt/delivery-w7/bootstrap.sh", permissions = "0755", encoding = "b64", content = filebase64("${path.module}/../../deploy/bootstrap.sh") },
      { path = "/opt/delivery-w7/host.env", permissions = "0600", content = join("\n", [
        "AWS_REGION=${var.aws_region}",
        "REGISTRY=${local.registry}",
        "REPOSITORY=${aws_ecr_repository.app.name}",
        "PARAMETER_PREFIX=${local.parameter_prefix}",
        "VOLUME_SERIAL=${replace(aws_ebs_volume.data.id, "-", "")}",
      ]) },
    ]
    runcmd = [["/opt/delivery-w7/bootstrap.sh"]]
  })}"
  tags = { Name = local.name }
}

resource "aws_volume_attachment" "data" {
  device_name = "/dev/sdf"
  volume_id   = aws_ebs_volume.data.id
  instance_id = aws_instance.app.id
}
