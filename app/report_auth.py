"""Server-resolved identities for the local W6 review demo."""
import hashlib
import hmac
import os
from dataclasses import dataclass
from pathlib import Path
from secrets import token_urlsafe
from typing import Literal

from dotenv import dotenv_values, set_key
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

PROJECTS = ("ALPHA", "BETA", "GAMMA")
ROLES = ("member", "pm", "admin")
_SECRET_NAME = "W6_REPORT_DEMO_SECRET"
_bearer = HTTPBearer(auto_error=False, scheme_name="W6DemoBearer")


@dataclass(frozen=True)
class ReportActor:
    project_id: str
    role: Literal["member", "pm", "admin"]

    @property
    def actor_id(self) -> str:
        return f"{self.project_id.lower()}-{self.role}"


def demo_token(actor: ReportActor) -> str:
    secret = os.environ[_SECRET_NAME].encode()
    signature = hmac.new(secret, actor.actor_id.encode(), hashlib.sha256).hexdigest()
    return f"{actor.actor_id}.{signature}"


def require_report_actor(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> ReportActor:
    if credentials is not None:
        name, separator, _ = credentials.credentials.partition(".")
        project, _, role = name.partition("-")
        if separator and project.upper() in PROJECTS and role in ROLES:
            if not os.environ.get(_SECRET_NAME):
                raise HTTPException(status_code=503, detail="report_review_not_configured")
            actor = ReportActor(project.upper(), role)
            if hmac.compare_digest(demo_token(actor).encode(), credentials.credentials.encode()):
                return actor
    raise HTTPException(status_code=401, detail="invalid_report_token", headers={"WWW-Authenticate": "Bearer"})


if __name__ == "__main__":
    env_file = Path(__file__).resolve().parents[1] / ".env"
    if not dotenv_values(env_file).get(_SECRET_NAME):
        set_key(env_file, _SECRET_NAME, token_urlsafe(32))
    print("W6 local review identities are configured.")
