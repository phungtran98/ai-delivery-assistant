"""Server-resolved identities for the delivery API."""
import hashlib
import hmac
import argparse
import json
import os
from dataclasses import dataclass
from pathlib import Path
from secrets import token_urlsafe
from typing import Literal

from dotenv import dotenv_values, set_key
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, TypeAdapter, ValidationError

from app.agent.schemas import ProjectKey

PROJECTS = ("ALPHA", "BETA", "GAMMA")
ROLES = ("member", "pm", "admin")
ACCESS_TOKEN_MIN_LENGTH = 32
ACCESS_TOKEN_MAX_LENGTH = 256
_SECRET_NAME = "W6_REPORT_DEMO_SECRET"
_bearer = HTTPBearer(auto_error=False, scheme_name="DeliveryBearer")
Role = Literal["member", "pm", "admin"]


class Account(BaseModel):
    actor_id: str = Field(pattern=r"^[A-Za-z0-9_.-]{1,64}$")
    token_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    project_id: ProjectKey
    role: Role
    audit_projects: list[ProjectKey] = Field(default_factory=list)


_accounts = TypeAdapter(list[Account])


@dataclass(frozen=True)
class ReportActor:
    project_id: str
    role: Role
    subject: str | None = None
    audit_projects: tuple[str, ...] = ()

    @property
    def actor_id(self) -> str:
        return self.subject or f"{self.project_id.lower()}-{self.role}"

    @property
    def audit_scope(self) -> tuple[str, ...]:
        return (self.project_id, *self.audit_projects)


def local_demo_enabled() -> bool:
    return os.environ.get("DELIVERY_MODE") == "local"


def require_local_demo() -> None:
    if not local_demo_enabled():
        raise HTTPException(status_code=404, detail="not_found")


def demo_token(actor: ReportActor) -> str:
    secret = os.environ[_SECRET_NAME].encode()
    signature = hmac.new(secret, actor.actor_id.encode(), hashlib.sha256).hexdigest()
    return f"{actor.actor_id}.{signature}"


def resolve_report_actor_from_token(token: str) -> ReportActor:
    if not (ACCESS_TOKEN_MIN_LENGTH <= len(token) <= ACCESS_TOKEN_MAX_LENGTH):
        raise HTTPException(status_code=401, detail="invalid_report_token", headers={"WWW-Authenticate": "Bearer"})
    if local_demo_enabled():
        name, separator, _ = token.partition(".")
        project, _, role = name.partition("-")
        if separator and project.upper() in PROJECTS and role in ROLES:
            if not os.environ.get(_SECRET_NAME):
                raise HTTPException(status_code=503, detail="report_review_not_configured")
            actor = ReportActor(project.upper(), role, audit_projects=PROJECTS if role == "admin" else ())
            if hmac.compare_digest(demo_token(actor).encode(), token.encode()):
                return actor
    else:
        from app.auth_store import actor_from_access_token

        if actor := actor_from_access_token(token):
            return actor
        try:
            accounts = _accounts.validate_json(os.environ.get("W7_ACCOUNTS_JSON", "[]"))
        except ValidationError:
            accounts = []
        digest = hashlib.sha256(token.encode()).hexdigest()
        matches = [account for account in accounts if hmac.compare_digest(account.token_sha256, digest)]
        if len(matches) == 1:
            account = matches[0]
            return ReportActor(account.project_id, account.role, account.actor_id, tuple(account.audit_projects))
    raise HTTPException(status_code=401, detail="invalid_report_token", headers={"WWW-Authenticate": "Bearer"})


def require_report_actor(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> ReportActor:
    if credentials is None:
        raise HTTPException(status_code=401, detail="invalid_report_token", headers={"WWW-Authenticate": "Bearer"})
    return resolve_report_actor_from_token(credentials.credentials)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Configure local demo identities or issue a staging access token.")
    parser.add_argument("--actor-id", help="Issue a staging token for a named account.")
    parser.add_argument("--project", choices=PROJECTS)
    parser.add_argument("--role", choices=ROLES)
    parser.add_argument("--audit-project", choices=PROJECTS, action="append", default=[])
    args = parser.parse_args()
    if args.actor_id:
        if not args.project or not args.role or (args.audit_project and args.role != "admin"):
            parser.error("A staging account needs --project and --role. Only admin can receive --audit-project.")
        token = token_urlsafe(32)
        account = Account(actor_id=args.actor_id, project_id=args.project, role=args.role,
                          audit_projects=args.audit_project, token_sha256=hashlib.sha256(token.encode()).hexdigest())
        print("Access token (give only to the account owner)\n" + token)
        print("Account entry for W7_ACCOUNTS_JSON\n" + json.dumps(account.model_dump()))
    else:
        env_file = Path(__file__).resolve().parents[1] / ".env"
        if not dotenv_values(env_file).get(_SECRET_NAME):
            set_key(env_file, _SECRET_NAME, token_urlsafe(32))
        print("W6 local review identities are configured.")
