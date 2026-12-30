"""Postgres-backed delivery users and issued bearer tokens."""
from __future__ import annotations

import hashlib
import os
import re
from secrets import token_urlsafe
from uuid import UUID

import psycopg
from fastapi import HTTPException

from app.passwords import hash_password, verify_password
from app.report_auth import PROJECTS, ROLES, ReportActor, local_demo_enabled

_USERNAME = re.compile(r"^[A-Za-z0-9_.-]{3,64}$")


def _conn():
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise HTTPException(status_code=503, detail="auth_store_unavailable")
    return psycopg.connect(url, connect_timeout=3)


def _row_to_actor(actor_id, project_id, role, audit_projects) -> ReportActor:
    return ReportActor(project_id, role, actor_id, tuple(audit_projects or ()))


def create_user(
    username: str,
    password: str,
    *,
    actor_id: str,
    project_id: str,
    role: str,
    audit_projects: tuple[str, ...] = (),
) -> None:
    if not _USERNAME.fullmatch(username):
        raise ValueError("username must be 3-64 characters: letters, numbers, _, ., -")
    if project_id not in PROJECTS or role not in ROLES:
        raise ValueError("invalid project_id or role")
    if audit_projects and role != "admin":
        raise ValueError("only admin users may have audit_projects")
    if any(p not in PROJECTS for p in audit_projects):
        raise ValueError("audit project out of range")
    digest = hash_password(password)
    with _conn() as db, db.cursor() as cur:
        cur.execute(
            """
            INSERT INTO delivery_users (username, password_hash, actor_id, project_id, role, audit_projects)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (username, digest, actor_id, project_id, role, list(audit_projects)),
        )
        db.commit()


def sign_in_with_password(username: str, password: str) -> tuple[ReportActor, str]:
    if local_demo_enabled():
        raise HTTPException(status_code=404, detail="not_found")
    try:
        with _conn() as db, db.cursor() as cur:
            cur.execute(
                """
                SELECT user_id, password_hash, actor_id, project_id, role, audit_projects
                FROM delivery_users WHERE username = %s
                """,
                (username,),
            )
            row = cur.fetchone()
            if row is None or not verify_password(password, row[1]):
                raise HTTPException(status_code=401, detail="invalid_credentials")
            user_id, _, actor_id, project_id, role, audit_projects = row
            actor = _row_to_actor(actor_id, project_id, role, audit_projects)
            token = token_urlsafe(32)
            cur.execute(
                "INSERT INTO delivery_access_tokens (token_sha256, user_id) VALUES (%s, %s)",
                (hashlib.sha256(token.encode()).hexdigest(), user_id),
            )
            db.commit()
    except psycopg.Error as exc:
        if exc.sqlstate == "42P01":
            raise HTTPException(status_code=503, detail="auth_store_unavailable") from exc
        raise HTTPException(status_code=503, detail="auth_store_unavailable") from exc
    return actor, token


def actor_from_access_token(token: str) -> ReportActor | None:
    if not os.environ.get("DATABASE_URL"):
        return None
    digest = hashlib.sha256(token.encode()).hexdigest()
    try:
        with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=3) as db, db.cursor() as cur:
            cur.execute(
                """
                SELECT u.user_id, u.actor_id, u.project_id, u.role, u.audit_projects
                FROM delivery_access_tokens t
                JOIN delivery_users u ON u.user_id = t.user_id
                WHERE t.token_sha256 = %s
                """,
                (digest,),
            )
            row = cur.fetchone()
    except psycopg.Error:
        return None
    if row is None:
        return None
    _, actor_id, project_id, role, audit_projects = row
    return _row_to_actor(actor_id, project_id, role, audit_projects)


def revoke_tokens_for_user(user_id: UUID) -> int:
    with _conn() as db, db.cursor() as cur:
        cur.execute("DELETE FROM delivery_access_tokens WHERE user_id = %s", (user_id,))
        return cur.rowcount