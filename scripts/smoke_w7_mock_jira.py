"""Exercise the packaged Lambda with synthetic HTTP API v2 events."""

import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from zipfile import ZipFile


def event(path: str, headers: dict[str, str]) -> dict:
    return {
        "version": "2.0",
        "routeKey": "$default",
        "rawPath": path,
        "rawQueryString": "",
        "headers": headers,
        "requestContext": {
            "stage": "$default",
            "http": {"method": "GET", "path": path, "sourceIp": "127.0.0.1"},
        },
        "isBase64Encoded": False,
    }


def main() -> None:
    os.environ["DELIVERY_MODE"] = "staging"
    os.environ["JIRA_SECRET"] = "synthetic-aws-secret"
    token = "synthetic-jira-smoke-" + "a" * 32
    sys.modules["boto3"] = SimpleNamespace(
        client=lambda _: SimpleNamespace(
            get_secret_value=lambda **_: {"SecretString": json.dumps({"token": token})}
        )
    )
    with TemporaryDirectory() as directory, ZipFile(Path(sys.argv[1])) as package:
        package.extractall(directory)
        sys.path.insert(0, directory)
        from jira_lambda import handler

        assert handler(event("/docs", {}), None)["statusCode"] == 401
        assert handler(event("/projects/ALPHA", {"authorization": "Bearer invalid"}), None)["statusCode"] == 401
        headers = {"authorization": "Bearer " + token, "x-allowed-project": "ALPHA"}
        result = handler(event("/projects/ALPHA", headers), None)
        assert result["statusCode"] == 200 and json.loads(result["body"])["project_key"] == "ALPHA"
        assert handler(event("/projects/BETA", headers), None)["statusCode"] == 403
        assert handler(event("/projects/ALPHA/sprints/1/issues", headers), None)["statusCode"] == 200
    print("W7 packaged Mock Jira Lambda smoke PASS")


if __name__ == "__main__":
    main()
