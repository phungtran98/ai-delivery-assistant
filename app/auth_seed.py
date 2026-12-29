"""Seed synthetic ALPHA member/PM users for W7 username/password sign-in."""
import os
import sys

from dotenv import load_dotenv

from app.auth_store import create_user

# Matches tests and local walkthroughs; rotate on any shared/staging host.
TRAINING_PASSWORD = "123456789"
SEEDS: tuple[tuple[str, str, str, str], ...] = (
    ("phung", "alpha-author", "ALPHA", "member"),
    ("phu", "alpha-reviewer", "ALPHA", "pm"),
)


def seed_alpha_training_users(*, password: str | None = None) -> tuple[str, ...]:
    import psycopg

    password = password or os.environ.get("W7_SEED_PASSWORD") or TRAINING_PASSWORD
    if len(password) < 8:
        raise ValueError("seed password must be at least 8 characters")
    created: list[str] = []
    for username, actor_id, project_id, role in SEEDS:
        try:
            create_user(
                username,
                password,
                actor_id=actor_id,
                project_id=project_id,
                role=role,
            )
        except psycopg.errors.UniqueViolation:
            print(f"Skip {username!r} (already exists).", file=sys.stderr)
            continue
        created.append(username)
        print(f"Created {username!r} ({project_id} {role}, actor_id={actor_id!r}).")
    return tuple(created)


def main() -> None:
    import psycopg

    load_dotenv()
    try:
        created = seed_alpha_training_users()
    except (ValueError, psycopg.Error) as exc:
        print(exc, file=sys.stderr)
        raise SystemExit(2) from exc
    if not created:
        print("No new users; sign in with existing ALPHA accounts via /auth/sign-in.")
        return
    print("Sign in via / or Streamlit with username + password (training fixture password).")


if __name__ == "__main__":
    main()