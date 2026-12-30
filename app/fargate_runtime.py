"""Prepare database credentials and start a W7 Fargate release task."""

import json
import os
import sys
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo

from app.auth_seed import seed_alpha_training_users
from app.rag.init_db import init_database
from app.rag.ingest import ingest_documents
from app.report_auth import _accounts


def database_url(user: str, password: str) -> str:
    return make_conninfo(
        host=os.environ["DB_HOST"],
        port=5432,
        dbname=os.environ["DB_NAME"],
        user=user,
        password=password,
        sslmode="verify-full",
        sslrootcert="/usr/local/share/ca-certificates/aws-rds.pem",
        connect_timeout=10,
    )


def prepare_database(user: str, password: str) -> None:
    admin_url = database_url(os.environ["DB_ADMIN_USER"], os.environ["DB_ADMIN_PASSWORD"])
    role = sql.Identifier(user)
    with psycopg.connect(admin_url) as connection:
        connection.execute("SELECT pg_advisory_xact_lock(7207)")
        connection.execute("CREATE EXTENSION IF NOT EXISTS vector")
        exists = connection.execute(
            "SELECT 1 FROM pg_roles WHERE rolname = %s", (user,)
        ).fetchone()
        if not exists:
            connection.execute(sql.SQL("CREATE ROLE {} LOGIN").format(role))
        connection.execute(
            sql.SQL("ALTER ROLE {} PASSWORD {}").format(role, sql.Literal(password))
        )
        connection.execute(sql.SQL("GRANT USAGE, CREATE ON SCHEMA public TO {}").format(role))


def verify_jira() -> None:
    request = Request(
        os.environ["MOCK_JIRA_URL"] + "/projects/ALPHA",
        headers={
            "Authorization": "Bearer " + os.environ["W7_JIRA_SERVICE_TOKEN"],
            "X-Allowed-Project": "ALPHA",
        },
    )
    with urlopen(request, timeout=15) as response:
        if json.load(response).get("project_key") != "ALPHA":
            raise ValueError("Unexpected Mock Jira project")


def main() -> None:
    _, mode = sys.argv
    model_url = urlsplit(os.environ["OPENAI_BASE_URL"])
    if model_url.scheme != "https" or not model_url.hostname or model_url.username:
        raise ValueError("OPENAI_BASE_URL must be an HTTPS URL without credentials")
    _accounts.validate_json(os.environ["W7_ACCOUNTS_JSON"])

    user, password = os.environ["DB_APP_USER"], os.environ["POSTGRES_PASSWORD"]
    os.environ["DATABASE_URL"] = database_url(user, password)
    if mode == "bootstrap":
        seed_password = os.environ["W7_SEED_PASSWORD"]
        if len(seed_password) < 12:
            raise ValueError("W7_SEED_PASSWORD must have at least 12 characters")
        verify_jira()
        prepare_database(user, password)
        init_database()
        ingest_documents()
        seed_alpha_training_users(password=seed_password)
    elif mode == "verify-jira":
        verify_jira()
    elif mode == "api":
        os.execvp("uvicorn", ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"])
    else:
        raise ValueError("Expected the api, bootstrap or verify-jira task mode")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, psycopg.Error) as error:
        # Connection strings and malformed secret values must stay out of ECS logs.
        print(f"W7 Fargate startup failed ({type(error).__name__}).", file=sys.stderr)
        sys.exit(1)
