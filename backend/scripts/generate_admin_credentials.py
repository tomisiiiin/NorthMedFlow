"""
One-time setup helper: generates the ADMIN_PASSWORD_HASH and JWT_SECRET_KEY
values to paste into the project-root .env (see .env.example). Run once
per person setting up a local .env - never commit the output anywhere.

Usage:
    cd backend
    .venv/Scripts/activate
    python scripts/generate_admin_credentials.py
"""

import getpass
import secrets

import bcrypt


def main() -> None:
    password = getpass.getpass("Choose an admin password: ")
    confirm = getpass.getpass("Confirm it: ")

    if password != confirm:
        print("Passwords didn't match - nothing generated.")
        return

    password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    jwt_secret = secrets.token_urlsafe(48)

    print("\nAdd these to the project-root .env (do not commit):\n")
    print(f"ADMIN_USERNAME=admin")
    print(f"ADMIN_PASSWORD_HASH={password_hash}")
    print(f"JWT_SECRET_KEY={jwt_secret}")


if __name__ == "__main__":
    main()
