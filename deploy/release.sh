#!/usr/bin/env bash
set -euo pipefail
umask 077
cd /opt/delivery-w7
source ./host.env

digest=${1:-}
[[ "$digest" =~ ^sha256:[a-f0-9]{64}$ ]] || { echo "Invalid image digest"; exit 2; }
[[ -f bootstrap-ready ]] && mountpoint -q /srv/delivery-data || { echo "EC2 bootstrap or storage is not ready"; exit 3; }
exec 9>release.lock
flock -n 9 || { echo "A staging deployment is already running"; exit 3; }

# Đọc SecureString vào file máy chủ, chỉ xuất tên lỗi khi thiếu tham số.
runtime=$(mktemp)
trap 'rm -f "$runtime"' EXIT
aws ssm get-parameters-by-path --region "$AWS_REGION" --path "$PARAMETER_PREFIX" \
    --with-decryption --output json |
    python3 -c '
import json, re, sys
from urllib.parse import quote
values = {p["Name"].rsplit("/", 1)[-1]: p["Value"] for p in json.load(sys.stdin)["Parameters"]}
required = ("OPENAI_API_KEY", "OPENAI_MODEL", "OPENAI_BASE_URL", "POSTGRES_PASSWORD", "W7_ACCOUNTS_JSON", "W7_JIRA_SERVICE_TOKEN")
optional = ("W4_MODEL", "W6_MODEL", "EMBEDDING_MODEL", "LLM_INPUT_USD_PER_1M", "LLM_OUTPUT_USD_PER_1M", "EMBEDDING_USD_PER_1M", "STAGING_EDGE")
for key in required:
    if not values.get(key):
        sys.exit("Missing runtime parameter: " + key)
if not values["OPENAI_BASE_URL"].startswith("https://"):
    sys.exit("The staging model endpoint must use HTTPS")
hostname = values.get("STAGING_HOSTNAME", "")
edge = values.get("STAGING_EDGE", "")
if hostname and not re.fullmatch(r"[a-z0-9][a-z0-9.-]*\.[a-z]{2,63}", hostname):
    sys.exit("Invalid public staging hostname")
if edge and edge not in ("ec2", "cloudfront"):
    sys.exit("Invalid STAGING_EDGE")
if edge == "cloudfront" and not hostname:
    sys.exit("STAGING_EDGE=cloudfront requires STAGING_HOSTNAME")
values["DATABASE_URL"] = "postgresql://delivery:" + quote(values["POSTGRES_PASSWORD"], safe="") + "@db:5432/delivery"
for key in (*required, *optional, "DATABASE_URL", "STAGING_HOSTNAME", "STAGING_EDGE"):
    if key in values:
        value = values[key]
        if any(ord(char) < 32 or ord(char) == 39 or ord(char) == 92 for char in value):
            sys.exit("Unsupported characters in runtime parameter: " + key)
        print(f"{key}=" + chr(39) + value + chr(39))
' > "$runtime"
printf 'POSTGRES_STORAGE=/srv/delivery-data/postgres\n' >> "$runtime"
mv -f "$runtime" runtime.env

export APP_IMAGE="$REGISTRY/$REPOSITORY@$digest"
profile=()
if grep -Eq "^STAGING_EDGE='cloudfront'$" runtime.env; then profile=(--profile cloudfront)
elif grep -Eq "^STAGING_HOSTNAME='[a-z0-9][a-z0-9.-]*'$" runtime.env; then profile=(--profile https); fi
compose() {
    docker compose -p delivery-w7 --env-file runtime.env -f compose.yml "${profile[@]}" "$@"
}
rollback() {
    if [[ -s current.digest ]]; then
        export APP_IMAGE="$REGISTRY/$REPOSITORY@$(cat current.digest)"
        echo "Restoring the previous deployment"
        compose up -d --wait --wait-timeout 90
        curl --fail --silent --show-error --max-time 5 http://127.0.0.1:8000/readyz >/dev/null
    else
        compose stop api jira caddy
    fi
}

# Đăng nhập ECR bằng role EC2, kéo image immutable và giữ lại DB.
aws ecr get-login-password --region "$AWS_REGION" | docker login --username AWS --password-stdin "$REGISTRY" >/dev/null
compose pull api jira
compose up -d --wait --wait-timeout 90 db
if ! compose run --rm --no-deps api python -m app.rag.init_db >/dev/null 2>&1 ||
   ! compose run --rm --no-deps api python -m app.rag.ingest >/dev/null 2>&1; then
    echo "Database schema or synthetic document indexing failed"
    exit 4
fi
compose run --rm --no-deps api python -m app.auth_seed
if ! compose up -d --wait --wait-timeout 90 ||
   ! curl --fail --silent --show-error --max-time 5 http://127.0.0.1:8000/readyz >/dev/null; then
    rollback
    exit 5
fi
printf '%s\n' "$digest" > current.digest.next
mv -f current.digest.next current.digest
printf 'Ready on image %s\n' "$digest"
