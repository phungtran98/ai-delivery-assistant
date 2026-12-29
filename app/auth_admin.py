"""Create delivery user accounts (username/password) in PostgreSQL."""
import argparse
import getpass
import sys

from dotenv import load_dotenv

from app.auth_store import create_user
from app.report_auth import PROJECTS, ROLES


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(description="Create a delivery user for username/password sign-in.")
    parser.add_argument("--username", required=True)
    parser.add_argument("--actor-id", required=True)
    parser.add_argument("--project", choices=PROJECTS, required=True)
    parser.add_argument("--role", choices=ROLES, required=True)
    parser.add_argument("--audit-project", choices=PROJECTS, action="append", default=[])
    parser.add_argument("--password", help="Omit to prompt securely.")
    args = parser.parse_args()
    password = args.password or getpass.getpass("Password (min 8 characters): ")
    if len(password) < 8:
        parser.error("Password must be at least 8 characters.")
    try:
        create_user(
            args.username,
            password,
            actor_id=args.actor_id,
            project_id=args.project,
            role=args.role,
            audit_projects=tuple(args.audit_project),
        )
    except ValueError as exc:
        print(exc, file=sys.stderr)
        raise SystemExit(2) from exc
    print(f"Created user {args.username!r} ({args.project} {args.role}). Sign in via /auth/sign-in.")


if __name__ == "__main__":
    main()