resource "aws_cloudwatch_log_group" "jira" {
  name              = "/aws/lambda/${local.name}-jira"
  retention_in_days = 7
}

resource "aws_lambda_function" "jira" {
  function_name    = "${local.name}-jira"
  role             = aws_iam_role.jira.arn
  handler          = "jira_lambda.handler"
  runtime          = "python3.13"
  architectures    = ["arm64"]
  filename         = "${path.module}/mock-jira.zip"
  source_code_hash = try(filebase64sha256("${path.module}/mock-jira.zip"), null)
  timeout          = 10
  memory_size      = 256
  environment {
    variables = {
      DELIVERY_MODE = "staging"
      JIRA_SECRET   = aws_secretsmanager_secret.settings["jira"].arn
    }
  }
  # GitHub Actions publishes later releases of this package.
  lifecycle {
    ignore_changes = [source_code_hash]
  }
  depends_on = [aws_cloudwatch_log_group.jira, aws_iam_role_policy.jira]
}

resource "aws_apigatewayv2_api" "jira" {
  name          = "${local.name}-jira"
  protocol_type = "HTTP"
}

resource "aws_apigatewayv2_integration" "jira" {
  api_id                 = aws_apigatewayv2_api.jira.id
  integration_type       = "AWS_PROXY"
  integration_uri        = aws_lambda_function.jira.invoke_arn
  payload_format_version = "2.0"
}

resource "aws_apigatewayv2_route" "jira" {
  api_id    = aws_apigatewayv2_api.jira.id
  route_key = "$default"
  target    = "integrations/${aws_apigatewayv2_integration.jira.id}"
}

resource "aws_apigatewayv2_stage" "jira" {
  api_id      = aws_apigatewayv2_api.jira.id
  name        = "$default"
  auto_deploy = true
}

resource "aws_lambda_permission" "jira" {
  statement_id  = "W7HttpApi"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.jira.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.jira.execution_arn}/*"
}
