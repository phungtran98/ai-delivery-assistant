#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

# Dùng stack và volume test riêng. Các token bên dưới chỉ dành cho test.
export APP_IMAGE=${1:-delivery-w7:local} APP_PORT=0
export POSTGRES_PASSWORD=w7-synthetic-smoke POSTGRES_STORAGE=pgdata
export DATABASE_URL=postgresql://delivery:w7-synthetic-smoke@db:5432/delivery
export OPENAI_API_KEY=synthetic-unused-key OPENAI_BASE_URL=https://example.invalid/v1 OPENAI_MODEL=fixture
export W7_JIRA_SERVICE_TOKEN=synthetic-jira-token-only-for-smoke
token=synthetic-member-token-only-for-compose-smoke
digest=$(printf '%s' "$token" | sha256sum | cut -d ' ' -f 1)
export W7_ACCOUNTS_JSON="[{ \"actor_id\": \"ci-smoke\", \"project_id\": \"ALPHA\", \"role\": \"member\", \"token_sha256\": \"$digest\" }]"
project="delivery-w7-smoke-$$"
compose() { docker compose --env-file /dev/null -p "$project" -f compose.staging.yml "$@"; }
cleanup() { compose down --volumes >/dev/null 2>&1 || true; }
trap cleanup EXIT

compose config --quiet
compose up -d --wait --wait-timeout 90 db jira
compose run --rm --no-deps api python -m app.rag.init_db
compose exec -T db psql -U delivery -d delivery -v ON_ERROR_STOP=1 <<'SQL'
INSERT INTO document_chunks (doc_id, project_id, text, embedding)
VALUES ('W7-SMOKE', 'ALPHA', 'Synthetic smoke fixture', ('[' || repeat('0,', 1535) || '1]')::vector);
SQL
compose up -d --wait --wait-timeout 90 api
base="http://$(compose port api 8000)"
curl --fail --silent --show-error "$base/readyz"
curl --fail --silent --show-error "$base/" | grep -q 'Delivery Assistant'
curl --fail --silent --show-error -H "Authorization: Bearer $token" "$base/session" | grep -q '"project_id":"ALPHA"'
status=$(curl --silent --show-error --output /dev/null --write-out '%{http_code}' "$base/session")
[[ "$status" == 401 ]]
printf '\nW7 Compose smoke PASS\n'
