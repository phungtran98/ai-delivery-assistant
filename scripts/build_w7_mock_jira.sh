#!/usr/bin/env bash
set -euo pipefail

repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
output=${1:-"$repo/infra/staging/mock-jira.zip"}
build=$(mktemp -d)
trap 'rm -rf -- "$build"' EXIT

python3 -m pip install --disable-pip-version-check --only-binary=:all: --no-compile \
  --implementation cp --python-version 3.13 --platform manylinux2014_aarch64 \
  --target "$build" -r "$repo/deploy/mock-jira-requirements.txt"

mkdir -p "$build/app/agent" "$build/data/jira"
cp "$repo"/app/{__init__,mock_jira,report_auth}.py "$build/app/"
cp "$repo"/app/agent/{__init__,schemas}.py "$build/app/agent/"
cp "$repo/data/jira/issues.json" "$build/data/jira/"
cp "$repo/deploy/jira_lambda.py" "$build/"

python3 - "$build" "$output" <<'PY'
from pathlib import Path
import shutil
import sys

source, output = map(Path, sys.argv[1:])
shutil.make_archive(str(output.resolve().with_suffix("")), "zip", source)
PY
