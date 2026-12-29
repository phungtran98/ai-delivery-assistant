#!/usr/bin/env bash
set -euo pipefail

usage() {
    cat <<'EOF'
bash scripts/ssm_w7.sh [shell]
bash scripts/ssm_w7.sh tunnel [local-port]

Profile mặc định: ttphun. Region mặc định: ap-southeast-1.
Đổi đích bằng W7_AWS_PROFILE, W7_AWS_REGION hoặc W7_INSTANCE_ID.
Chế độ tunnel chuyển cổng local 18000 tới FastAPI ở cổng 8000 trên EC2.
EOF
}

mode=${1:-shell}
case "$mode" in
    -h|--help) usage; exit 0 ;;
    shell) [[ $# -le 1 ]] || { usage >&2; exit 2; } ;;
    tunnel)
        [[ $# -le 2 ]] || { usage >&2; exit 2; }
        local_port=${2:-18000}
        if [[ ! "$local_port" =~ ^[1-9][0-9]{0,4}$ ]] || (( local_port > 65535 )); then
            printf '%s\n' 'Cổng local phải là số nguyên từ 1 đến 65535.' >&2
            exit 2
        fi
        ;;
    *) usage >&2; exit 2 ;;
esac

for command_name in aws session-manager-plugin; do
    if ! command -v "$command_name" >/dev/null; then
        printf 'Thiếu lệnh %s trên máy local.\n' "$command_name" >&2
        exit 1
    fi
done

aws_cli=(aws --profile "${W7_AWS_PROFILE:-ttphun}" --region "${W7_AWS_REGION:-ap-southeast-1}" --no-cli-pager)
instance_id=${W7_INSTANCE_ID:-}

if [[ -z "$instance_id" ]]; then
    # Tra theo tag của Terraform để dùng được cả từ máy không giữ local state.
    instance_id=$("${aws_cli[@]}" ec2 describe-instances \
        --filters Name=tag:Name,Values=delivery-w7-staging Name=tag:Environment,Values=w7-staging \
                  Name=tag:Project,Values=ai-delivery-assistant Name=instance-state-name,Values=running \
        --query 'Reservations[].Instances[].InstanceId' --output text)
    if [[ -z "$instance_id" || "$instance_id" == None ]]; then
        printf '%s\n' 'Chưa tìm thấy EC2 W7 đang chạy. Kiểm tra Terraform apply hoặc trạng thái EC2 trước.' >&2
        exit 1
    fi
fi

if [[ ! "$instance_id" =~ ^i-([a-f0-9]{8}|[a-f0-9]{17})$ ]]; then
    printf '%s\n' 'Cần đúng một EC2. Đặt W7_INSTANCE_ID thành ID của EC2 muốn kết nối.' >&2
    exit 2
fi

if [[ "$mode" == shell ]]; then
    exec "${aws_cli[@]}" ssm start-session --target "$instance_id"
fi

printf 'Giữ terminal này mở và truy cập http://127.0.0.1:%s sau khi deploy app.\n' "$local_port" >&2
exec "${aws_cli[@]}" ssm start-session --target "$instance_id" \
    --document-name AWS-StartPortForwardingSession \
    --parameters "{\"portNumber\":[\"8000\"],\"localPortNumber\":[\"$local_port\"]}"
