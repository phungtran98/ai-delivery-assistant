resource "aws_ecr_repository" "api" {
  name                 = local.name
  image_tag_mutability = "IMMUTABLE"
  force_delete         = true
  image_scanning_configuration { scan_on_push = true }
}

resource "aws_ecr_lifecycle_policy" "api" {
  repository = aws_ecr_repository.api.name
  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "Remove untagged images and retain tagged releases until teardown"
      selection    = { tagStatus = "untagged", countType = "sinceImagePushed", countUnit = "days", countNumber = 7 }
      action       = { type = "expire" }
    }]
  })
}

resource "aws_db_subnet_group" "staging" {
  name       = local.name
  subnet_ids = aws_subnet.private[*].id
}

resource "aws_db_instance" "staging" {
  identifier                  = local.name
  engine                      = "postgres"
  engine_version              = "16"
  instance_class              = "db.t4g.micro"
  storage_type                = "gp3"
  allocated_storage           = 20
  storage_encrypted           = true
  db_name                     = "delivery"
  username                    = "delivery_admin"
  manage_master_user_password = true
  db_subnet_group_name        = aws_db_subnet_group.staging.name
  vpc_security_group_ids      = [aws_security_group.database.id]
  publicly_accessible         = false
  multi_az                    = false
  backup_retention_period     = 1
  # The demo uses synthetic data and is removed at the end of the review.
  skip_final_snapshot      = true
  delete_automated_backups = true
}

# Create secret metadata in Terraform. Populate values outside Terraform state.
resource "aws_secretsmanager_secret" "settings" {
  for_each                = toset(["app", "jira", "seed"])
  name                    = "${local.name}/${each.key}"
  recovery_window_in_days = 0
}

resource "aws_cloudwatch_log_group" "api" {
  name              = "/ecs/${local.name}"
  retention_in_days = 7
}

resource "aws_ecs_cluster" "staging" {
  name = local.name
}

locals {
  task_environment = {
    DELIVERY_MODE   = "staging"
    EMBEDDING_MODEL = "text-embedding-3-small"
    DB_HOST         = aws_db_instance.staging.address
    DB_NAME         = aws_db_instance.staging.db_name
    DB_APP_USER     = "delivery_app"
    MOCK_JIRA_URL   = aws_apigatewayv2_api.jira.api_endpoint
  }
  app_secret_keys = toset(["OPENAI_API_KEY", "OPENAI_BASE_URL", "OPENAI_MODEL", "POSTGRES_PASSWORD", "W7_ACCOUNTS_JSON"])
  app_secret_refs = concat(
    [for key in local.app_secret_keys : { name = key, valueFrom = "${aws_secretsmanager_secret.settings["app"].arn}:${key}::" }],
    [{ name = "W7_JIRA_SERVICE_TOKEN", valueFrom = "${aws_secretsmanager_secret.settings["jira"].arn}:token::" }],
  )
  bootstrap_secret_refs = [
    { name = "DB_ADMIN_USER", valueFrom = "${aws_db_instance.staging.master_user_secret[0].secret_arn}:username::" },
    { name = "DB_ADMIN_PASSWORD", valueFrom = "${aws_db_instance.staging.master_user_secret[0].secret_arn}:password::" },
    { name = "W7_SEED_PASSWORD", valueFrom = "${aws_secretsmanager_secret.settings["seed"].arn}:password::" },
  ]
}

resource "aws_ecs_task_definition" "release" {
  for_each                 = toset(["api", "bootstrap"])
  family                   = "${local.name}-${each.key}"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 512
  memory                   = 1024
  execution_role_arn       = aws_iam_role.execution[each.key].arn
  runtime_platform {
    cpu_architecture        = "ARM64"
    operating_system_family = "LINUX"
  }
  container_definitions = jsonencode([merge({
    name       = "api"
    image      = "${aws_ecr_repository.api.repository_url}:bootstrap"
    essential  = true
    entryPoint = ["python", "-m", "app.fargate_runtime"]
    command    = [each.key]
    environment = [
      for key, value in merge(local.task_environment, var.model_options) : { name = key, value = value }
    ]
    secrets = each.key == "bootstrap" ? concat(local.app_secret_refs, local.bootstrap_secret_refs) : local.app_secret_refs
    logConfiguration = {
      logDriver = "awslogs"
      options = {
        awslogs-group         = aws_cloudwatch_log_group.api.name
        awslogs-region        = var.aws_region
        awslogs-stream-prefix = each.key
      }
    }
    }, each.key == "api" ? {
    portMappings = [{ containerPort = 8000, protocol = "tcp" }]
  } : {})])
}

resource "aws_ecs_service" "api" {
  name                              = "api"
  cluster                           = aws_ecs_cluster.staging.id
  task_definition                   = aws_ecs_task_definition.release["api"].arn
  launch_type                       = "FARGATE"
  platform_version                  = "1.4.0"
  desired_count                     = 0
  health_check_grace_period_seconds = 45
  deployment_circuit_breaker {
    enable   = true
    rollback = true
  }
  network_configuration {
    subnets          = aws_subnet.tasks[*].id
    security_groups  = [aws_security_group.tasks.id]
    assign_public_ip = true
  }
  load_balancer {
    target_group_arn = aws_lb_target_group.api.arn
    container_name   = "api"
    container_port   = 8000
  }
  # GitHub deploys an immutable revision and starts the service after DB setup.
  lifecycle {
    ignore_changes = [task_definition, desired_count]
  }
  depends_on = [aws_lb_listener_rule.api]
}
