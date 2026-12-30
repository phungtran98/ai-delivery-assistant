"""Adapt the existing read-only FastAPI Mock Jira to HTTP API Lambda events."""

import hmac
import json
import os
from functools import lru_cache

import boto3
from mangum import Mangum

from app.mock_jira import app

adapter = Mangum(app, lifespan="off")


@lru_cache(maxsize=1)
def service_token() -> str:
    response = boto3.client("secretsmanager").get_secret_value(SecretId=os.environ["JIRA_SECRET"])
    return json.loads(response["SecretString"])["token"]


def handler(event, context):
    headers = event.get("headers") or {}
    authorization = next(
        (value for name, value in headers.items() if name.lower() == "authorization"), ""
    )
    if authorization.startswith("Bearer "):
        token = service_token()
        if hmac.compare_digest(authorization.encode(), f"Bearer {token}".encode()):
            os.environ["W7_JIRA_SERVICE_TOKEN"] = token
            return adapter(event, context)
    return {
        "statusCode": 401,
        "headers": {"content-type": "application/json"},
        "body": '{"detail":"Unauthorized Jira service"}',
    }
