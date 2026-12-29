resource "aws_iam_role" "app" {
  name = "${local.name}-ec2"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Principal = { Service = "ec2.amazonaws.com" }, Action = "sts:AssumeRole" }]
  })
}

resource "aws_iam_role_policy_attachment" "ssm" {
  role       = aws_iam_role.app.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_role_policy" "runtime" {
  name = "ReadW7Runtime"
  role = aws_iam_role.app.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = "ecr:GetAuthorizationToken", Resource = "*" },
      { Effect = "Allow", Action = ["ecr:BatchCheckLayerAvailability", "ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer"], Resource = aws_ecr_repository.app.arn },
      {
        Effect = "Allow", Action = "ssm:GetParametersByPath", Resource = [
          "arn:aws:ssm:${var.aws_region}:${var.aws_account_id}:parameter${local.parameter_prefix}",
          "arn:aws:ssm:${var.aws_region}:${var.aws_account_id}:parameter${local.parameter_prefix}/*",
        ]
      },
      {
        # Policy SSM quản lý agent có quyền đọc parameter rộng. Chặn ngoài prefix W7.
        Effect = "Deny", Action = "ssm:GetParameter*", NotResource = [
          "arn:aws:ssm:${var.aws_region}:${var.aws_account_id}:parameter${local.parameter_prefix}",
          "arn:aws:ssm:${var.aws_region}:${var.aws_account_id}:parameter${local.parameter_prefix}/*",
        ]
      },
    ]
  })
}

resource "aws_iam_instance_profile" "app" {
  name = aws_iam_role.app.name
  role = aws_iam_role.app.name
}

resource "aws_iam_openid_connect_provider" "github" {
  count          = var.create_github_oidc_provider ? 1 : 0
  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
}

resource "aws_iam_role" "github" {
  name = "${local.name}-github"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Principal = {
        Federated = var.create_github_oidc_provider ? aws_iam_openid_connect_provider.github[0].arn : "arn:aws:iam::${var.aws_account_id}:oidc-provider/token.actions.githubusercontent.com"
      }
      Action = "sts:AssumeRoleWithWebIdentity"
      Condition = {
        StringEquals = {
          "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
          "token.actions.githubusercontent.com:sub" = "repo:${coalesce(var.github_oidc_repository_claim, var.github_repository)}:ref:refs/heads/${var.deploy_branch}"
        }
      }
    }]
  })
}

resource "aws_ssm_document" "release" {
  name            = "${local.name}-release"
  document_type   = "Command"
  document_format = "JSON"
  # Pipeline chỉ gửi digest hợp lệ cho script đã cài trên EC2.
  content = jsonencode({
    schemaVersion = "2.2"
    description   = "Deploy a verified W7 image digest"
    parameters = {
      imageDigest = { type = "String", allowedPattern = "^sha256:[a-f0-9]{64}$" }
    }
    mainSteps = [{
      action = "aws:runShellScript"
      name   = "DeployImage"
      inputs = {
        timeoutSeconds = "600"
        runCommand     = ["/opt/delivery-w7/release.sh '{{ imageDigest }}'"]
      }
    }]
  })
}

resource "aws_iam_role_policy" "github" {
  name = "PushAndDeployW7"
  role = aws_iam_role.github.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = ["ecr:GetAuthorizationToken", "ssm:GetCommandInvocation"], Resource = "*" },
      { Effect = "Allow", Action = [
        "ecr:DescribeImages", "ecr:BatchCheckLayerAvailability", "ecr:InitiateLayerUpload",
        "ecr:UploadLayerPart", "ecr:CompleteLayerUpload", "ecr:PutImage",
      ], Resource = aws_ecr_repository.app.arn },
      { Effect = "Allow", Action = "ssm:SendCommand", Resource = [aws_ssm_document.release.arn, aws_instance.app.arn] },
      {
        Effect   = "Allow",
        Action   = ["s3:GetObject", "s3:PutObject", "s3:ListBucket"],
        Resource = [aws_s3_bucket.terraform_state.arn, "${aws_s3_bucket.terraform_state.arn}/*"],
      },
      {
        Effect   = "Allow",
        Action   = ["dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:DeleteItem"],
        Resource = aws_dynamodb_table.terraform_lock.arn,
      },
    ]
  })
}
