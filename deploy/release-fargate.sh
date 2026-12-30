#!/usr/bin/env bash
set -euo pipefail

: "${W7_RELEASE_CONFIG:?Set W7_RELEASE_CONFIG from Terraform outputs}"
: "${GITHUB_SHA:?GitHub commit SHA is required}"
config() { jq -er "$1" <<<"$W7_RELEASE_CONFIG"; }
repository=$(config .repository)
registry=$(config .registry)
cluster=$(config .cluster)
service=$(config .service)
jira=$(config .jira_function)
web_bucket=$(config .web_bucket)
distribution=$(config .distribution)
url=$(config .url)
[[ "$url" == https://*.cloudfront.net ]]

image="$registry/$repository:$GITHUB_SHA"
digest=$(aws ecr describe-images --repository-name "$repository" --image-ids "imageTag=$GITHUB_SHA" \
  --query 'imageDetails[0].imageDigest' --output text 2>/dev/null || true)
if [[ ! "$digest" =~ ^sha256:[a-f0-9]{64}$ ]]; then
  aws ecr get-login-password | docker login --username AWS --password-stdin "$registry"
  gzip -dc w7-image.tar.gz | docker load
  docker tag delivery-w7:ci "$image"
  docker push "$image"
  digest=$(aws ecr describe-images --repository-name "$repository" --image-ids "imageTag=$GITHUB_SHA" \
    --query 'imageDetails[0].imageDigest' --output text)
fi
[[ "$digest" =~ ^sha256:[a-f0-9]{64}$ ]]
image="$registry/$repository@$digest"

aws lambda update-function-code --function-name "$jira" --zip-file fileb://mock-jira.zip >/dev/null
aws lambda wait function-updated --function-name "$jira"

register_task() {
  local template="$1" definition
  definition=$(aws ecs describe-task-definition --task-definition "$template" --query taskDefinition --output json |
    jq -c --arg image "$image" '
      del(.taskDefinitionArn, .revision, .status, .requiresAttributes, .compatibilities,
          .registeredAt, .registeredBy, .deregisteredAt) |
      .containerDefinitions[0].image = $image
    ')
  aws ecs register-task-definition --cli-input-json "$definition" --query taskDefinition.taskDefinitionArn --output text
}

bootstrap_def=$(register_task "$(config .bootstrap_template)")
bootstrap_task=$(aws ecs run-task --cluster "$cluster" --launch-type FARGATE --task-definition "$bootstrap_def" \
  --network-configuration "$(config '.network | tojson')" --output json |
  jq -er 'if (.failures | length > 0) then error(.failures | tostring) else .tasks[0].taskArn end')
aws ecs wait tasks-stopped --cluster "$cluster" --tasks "$bootstrap_task"
aws ecs describe-tasks --cluster "$cluster" --tasks "$bootstrap_task" --output json |
  jq -e '.tasks[0] | if .containers[0].exitCode == 0 then true else error(.stoppedReason // "Bootstrap task failed") end'

api_def=$(register_task "$(config .api_template)")
aws ecs update-service --cluster "$cluster" --service "$service" --task-definition "$api_def" --desired-count 1 >/dev/null
aws ecs wait services-stable --cluster "$cluster" --services "$service"
aws ecs describe-services --cluster "$cluster" --services "$service" --output json |
  jq -e --arg expected "$api_def" '.services[0] | .taskDefinition == $expected and .runningCount == 1'
curl --fail --silent --show-error --retry 6 --retry-all-errors --retry-delay 5 --max-time 20 "$url/api/readyz" |
  jq -e '.status == "ready"'
status=$(curl --silent --show-error --output /dev/null --write-out '%{http_code}' --max-time 20 "$url/api/session")
[[ "$status" == "401" ]]

# Upload hashed assets first so old and new index.html can both resolve their bundles.
aws s3 sync w7-web "s3://$web_bucket/" --exclude index.html --cache-control 'public,max-age=31536000,immutable' --only-show-errors
aws s3 cp w7-web/index.html "s3://$web_bucket/index.html" --content-type text/html \
  --cache-control 'no-cache' --only-show-errors
aws cloudfront create-invalidation --distribution-id "$distribution" --paths / /index.html >/dev/null
curl --fail --silent --show-error --retry 5 --retry-all-errors --retry-delay 4 --max-time 15 "$url/" >/dev/null

printf 'Staging %s\n\nImage `%s`\n' "$url" "$image" >>"${GITHUB_STEP_SUMMARY:-/dev/null}"
