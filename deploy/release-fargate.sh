#!/usr/bin/env bash
set -euo pipefail

fail() { printf 'W7: %s\n' "$*" >&2; exit 1; }
mode=${1:-}
[[ "$mode" == release || "$mode" == rollback ]] || fail 'Usage: release-fargate.sh release|rollback'
: "${W7_RELEASE_CONFIG:?Set W7_RELEASE_CONFIG from Terraform outputs}"
: "${W7_RELEASE_TAG:?Set the W7 release tag}"
[[ "$W7_RELEASE_TAG" =~ ^w7-v[0-9]+([.][0-9]+){0,2}$ ]] || fail 'Use a release tag such as w7-v1 or w7-v1.2.3'

config() { jq -er "$1" <<<"$W7_RELEASE_CONFIG"; }
repository=$(config .repository)
registry=$(config .registry)
cluster=$(config .cluster)
service=$(config .service)
jira=$(config .jira_function)
web_bucket=$(config .web_bucket)
release_bucket=$(config .release_bucket)
distribution=$(config .distribution)
url=$(config .url)
db_resource_id=$(config .db_resource_id)
network=$(config '.network | tojson')
[[ "$url" == https://*.cloudfront.net ]] || fail 'Expected the W7 CloudFront URL'

scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
prefix="releases/$W7_RELEASE_TAG"
bundle="$scratch/bundle.tar.gz"
build="$scratch/build.json"
manifest="$scratch/release.json"
web="$scratch/w7-web"
zip="$scratch/mock-jira.zip"
db_state="$scratch/database.json"
db_key=state/database.json

sha256() { sha256sum "$@" | cut -d ' ' -f 1; }
object_exists() {
  local contents
  contents=$(aws s3api list-objects-v2 --bucket "$release_bucket" --prefix "$1" --output json) || \
    fail "Cannot list release archive $1"
  jq -e --arg key "$1" 'any(.Contents[]?; .Key == $key)' <<<"$contents" >/dev/null
}
download() {
  aws s3api get-object --bucket "$release_bucket" --key "$1" "$2" >/dev/null
}
put() {
  local key=$1 body=$2
  shift 2
  aws s3api put-object --bucket "$release_bucket" --key "$key" --body "$body" "$@" >/dev/null
}
pack_release() {
  local image_tag image_uri digest
  : "${GITHUB_RUN_ID:?GitHub run ID required}" "${GITHUB_RUN_ATTEMPT:?GitHub run attempt required}"
  [[ "$GITHUB_RUN_ID" =~ ^[0-9]+$ && "$GITHUB_RUN_ATTEMPT" =~ ^[0-9]+$ ]] || fail 'Invalid GitHub run identity'
  image_tag="$W7_RELEASE_TAG-build-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
  image_uri="$registry/$repository:$image_tag"
  aws ecr get-login-password | docker login --username AWS --password-stdin "$registry"
  gzip -dc w7-image.tar.gz | docker load
  docker tag delivery-w7:ci "$image_uri"
  docker push "$image_uri"
  digest=$(aws ecr describe-images --repository-name "$repository" --image-ids "imageTag=$image_tag" \
    --query 'imageDetails[0].imageDigest' --output text)
  [[ "$digest" =~ ^sha256:[a-f0-9]{64}$ ]] || fail 'ECR did not return an image digest'

  cp -R w7-web "$web"
  cp mock-jira.zip "$zip"
  jq -n --arg tag "$W7_RELEASE_TAG" --arg commit "$source_commit" --arg digest "$digest" \
    --arg schema "$schema_hash" --arg db "$db_resource_id" --arg jira "$(sha256 "$zip")" --arg index "$(sha256 "$web/index.html")" \
    '{tag:$tag,commit:$commit,image_digest:$digest,db_schema_sha256:$schema,db_resource_id:$db,jira_sha256:$jira,index_sha256:$index}' >"$build"
  tar -C "$scratch" -czf "$bundle" build.json mock-jira.zip w7-web
  # Retain the tested package after a partial deploy so a rerun can restore the same bytes.
  put "$prefix/bundle.tar.gz" "$bundle" --if-none-match '*'
}
load_bundle() {
  tar -C "$scratch" -xzf "$bundle"
  [[ -s "$zip" && -s "$web/index.html" ]] || fail 'Release ZIP or frontend index is missing'
  jq -e --arg tag "$W7_RELEASE_TAG" --arg db "$db_resource_id" '
    .tag == $tag and .db_resource_id == $db and (.commit | test("^[a-f0-9]{40}$")) and
    (.image_digest | test("^sha256:[a-f0-9]{64}$")) and
    (.db_schema_sha256 | test("^[a-f0-9]{64}$"))
  ' "$build" >/dev/null || fail 'Invalid archived release metadata'
  jq -e --arg jira "$(sha256 "$zip")" --arg index "$(sha256 "$web/index.html")" \
    '.jira_sha256 == $jira and .index_sha256 == $index' "$build" >/dev/null || fail 'Archived asset checksum mismatch'
  digest=$(jq -er .image_digest "$build")
  image="$registry/$repository@$digest"
  aws ecr describe-images --repository-name "$repository" --image-ids "imageDigest=$digest" >/dev/null
}
publish_jira() {
  local actual expected
  expected=$(openssl dgst -sha256 -binary "$zip" | base64 -w0)
  aws lambda update-function-code --function-name "$jira" --zip-file "fileb://$zip" >/dev/null
  aws lambda wait function-updated --function-name "$jira"
  actual=$(aws lambda get-function-configuration --function-name "$jira" --query CodeSha256 --output text)
  [[ "$actual" == "$expected" ]] || fail 'Lambda is not running the archived ZIP'
}
register_task() {
  aws ecs describe-task-definition --task-definition "$1" --query taskDefinition --output json |
    jq -c --arg image "$image" '
      del(.taskDefinitionArn, .revision, .status, .requiresAttributes, .compatibilities,
          .registeredAt, .registeredBy, .deregisteredAt) |
      .containerDefinitions[0].image = $image
    ' >"$scratch/task-definition.json"
  aws ecs register-task-definition --cli-input-json "file://$scratch/task-definition.json" \
    --query taskDefinition.taskDefinitionArn --output text
}
run_task() {
  local definition=$1 task
  shift
  task=$(aws ecs run-task --cluster "$cluster" --launch-type FARGATE --task-definition "$definition" \
    --network-configuration "$network" "$@" --output json |
    jq -er 'if (.failures | length > 0) then error(.failures | tostring) else .tasks[0].taskArn end')
  aws ecs wait tasks-stopped --cluster "$cluster" --tasks "$task"
  aws ecs describe-tasks --cluster "$cluster" --tasks "$task" --output json |
    jq -e '.tasks[0] | if .containers[0].exitCode == 0 then true else error(.stoppedReason // "Task failed") end' >/dev/null
}
record_schema_state() {
  jq -n --arg status "$1" --arg schema "$schema_hash" --arg db "$db_resource_id" --arg tag "$W7_RELEASE_TAG" \
    '{status:$status,db_schema_sha256:$schema,db_resource_id:$db,tag:$tag}' >"$db_state"
  put "$db_key" "$db_state" --content-type application/json
}
publish_api() {
  local status
  aws ecs update-service --cluster "$cluster" --service "$service" --task-definition "$api_def" --desired-count 1 >/dev/null
  aws ecs wait services-stable --cluster "$cluster" --services "$service"
  aws ecs describe-services --cluster "$cluster" --services "$service" --output json |
    jq -e --arg task "$api_def" '.services[0] | .taskDefinition == $task and .runningCount == 1' >/dev/null
  curl --fail --silent --show-error --retry 6 --retry-all-errors --retry-delay 5 --max-time 20 "$url/api/readyz" |
    jq -e '.status == "ready"' >/dev/null
  status=$(curl --silent --show-error --output /dev/null --write-out '%{http_code}' --max-time 20 "$url/api/session")
  [[ "$status" == "401" ]] || fail 'The session endpoint did not reject an anonymous request'
}
publish_web() {
  local invalidation file key
  # Copy assets before changing index.html, then wait for CloudFront before verifying bytes.
  aws s3 cp "$web/" "s3://$web_bucket/" --recursive --exclude '*' --include 'assets/*' \
    --cache-control 'public,max-age=31536000,immutable' --only-show-errors
  aws s3 cp "$web/" "s3://$web_bucket/" --recursive --exclude 'assets/*' --exclude 'index.html' \
    --cache-control 'no-cache' --only-show-errors
  aws s3 cp "$web/index.html" "s3://$web_bucket/index.html" --content-type text/html \
    --cache-control 'no-cache' --only-show-errors
  invalidation=$(aws cloudfront create-invalidation --distribution-id "$distribution" --paths '/*' \
    --query 'Invalidation.Id' --output text)
  aws cloudfront wait invalidation-completed --distribution-id "$distribution" --id "$invalidation"
  curl --fail --silent --show-error --retry 3 --max-time 20 "$url/" |
    cmp - "$web/index.html" || fail 'CloudFront returned a different index.html'
  while IFS= read -r -d '' file; do
    key=${file#"$web/"}
    [[ "$key" == index.html ]] && continue
    curl --fail --silent --show-error --retry 3 --max-time 20 "$url/$key" |
      cmp - "$file" || fail "CloudFront returned different bytes for $key"
  done < <(find "$web" -type f -print0)
}

if [[ "$mode" == release ]]; then
  source_commit=$(git rev-parse HEAD)
  schema_hash=$(sha256sum app/auth.sql app/rag/schema.sql app/reports.sql app/rag/init_db.py | sha256sum | cut -d ' ' -f 1)

  if object_exists "$prefix/release.json"; then
    fail 'This tag already deployed successfully. Use the rollback workflow to redeploy it.'
  fi
  if object_exists "$prefix/bundle.tar.gz"; then
    download "$prefix/bundle.tar.gz" "$bundle"
  else
    pack_release
  fi
  load_bundle
  jq -e --arg commit "$source_commit" --arg schema "$schema_hash" \
    '.commit == $commit and .db_schema_sha256 == $schema' "$build" >/dev/null || \
    fail 'Tag already has artifacts from a different commit or schema'

  publish_jira
  bootstrap_def=$(register_task "$(config .bootstrap_template)")
  # A failed bootstrap may have changed RDS. Block rollback until a bootstrap finishes cleanly.
  record_schema_state pending
  run_task "$bootstrap_def"
  record_schema_state ready
  api_def=$(register_task "$(config .api_template)")
else
  download "$prefix/release.json" "$manifest"
  download "$db_key" "$db_state"
  schema_hash=$(jq -er .db_schema_sha256 "$manifest")
  jq -e --arg schema "$schema_hash" --arg db "$db_resource_id" \
    '.status == "ready" and .db_schema_sha256 == $schema and .db_resource_id == $db' "$db_state" >/dev/null || \
    fail 'Database state is unknown or its schema differs from this release. Review RDS before rollback.'

  download "$prefix/bundle.tar.gz" "$bundle"
  jq -e --arg sum "$(sha256 "$bundle")" '.bundle_sha256 == $sum' "$manifest" >/dev/null || \
    fail 'Release bundle checksum mismatch'
  load_bundle
  jq -e --slurpfile build "$build" '. as $release | $build[0] | . == ($release | del(.bundle_sha256,.api_task_definition,.deployed_at))' \
    "$manifest" >/dev/null || fail 'Release manifest does not match the archive'
  api_def=$(jq -er .api_task_definition "$manifest")
  aws ecs describe-task-definition --task-definition "$api_def" --query taskDefinition --output json |
    jq -e --arg image "$image" '.status == "ACTIVE" and .containerDefinitions[0].image == $image' >/dev/null || \
    fail 'Archived ECS task definition is unavailable or points at the wrong image'

  publish_jira
  # Use the archived API image and service credentials for a read-only check, without bootstrap.
  run_task "$api_def" --overrides '{"containerOverrides":[{"name":"api","command":["verify-jira"]}]}'
fi

publish_api
publish_web

if [[ "$mode" == release ]]; then
  jq --arg bundle "$(sha256 "$bundle")" --arg task "$api_def" --arg time "$(date -u +%FT%TZ)" \
    '. + {bundle_sha256:$bundle,api_task_definition:$task,deployed_at:$time}' "$build" >"$manifest"
  put "$prefix/release.json" "$manifest" --content-type application/json --if-none-match '*'
fi
jq --arg mode "$mode" --arg time "$(date -u +%FT%TZ)" '. + {operation:$mode,verified_at:$time}' \
  "$manifest" >"$scratch/live.json"
put state/live.json "$scratch/live.json" --content-type application/json
printf 'W7 %s %s verified at %s\nImage %s\nTask definition %s\n' \
  "$mode" "$W7_RELEASE_TAG" "$url" "$image" "$api_def" | tee -a "${GITHUB_STEP_SUMMARY:-/dev/null}"
