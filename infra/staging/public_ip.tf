# Cấu hình proxy trên EC2 hiện có, độc lập với cloud-init và image ứng dụng.
resource "aws_ssm_document" "public_ip_proxy" {
  count           = var.staging_public_ipv4 == "" ? 0 : 1
  name            = "${local.name}-public-ip"
  document_type   = "Command"
  document_format = "JSON"
  content = jsonencode({
    schemaVersion = "2.2"
    description   = "Start or stop the trusted HTTPS IP proxy for W7"
    parameters    = { operation = { type = "String", default = "start", allowedValues = ["start", "stop"] } }
    mainSteps = [{
      action = "aws:runShellScript"
      name   = "ConfigurePublicIP"
      inputs = {
        timeoutSeconds = "300"
        runCommand = [
          "#!/usr/bin/env bash",
          "W7_PUBLIC_IPV4='${var.staging_public_ipv4}'",
          "W7_PROXY_OPERATION='{{ operation }}'",
          file("${path.module}/../../deploy/public-ip-proxy.sh"),
        ]
      }
    }]
  })
  lifecycle {
    precondition {
      condition     = var.staging_public_ipv4 == aws_instance.app.public_ip
      error_message = "Use the existing EC2 instance's current public IPv4 address."
    }
  }
}
