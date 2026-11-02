"""
Admin authentication - a single shared login that gates the API, not a
full user-account system. NorthMedFlow has one admin credential (shared
between Tomisin and Aditi), not per-person accounts, so there's no users
table: the username and a bcrypt hash of the password live in the
project-root .env, same place DATABASE_URL already lives.

Flow: POST /auth/login with the username/password -> if they match, get
back a signed JWT. Every other endpoint requires that JWT in an
Authorization: Bearer <token> header (see get_current_admin below).
"""

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated

import bcrypt
import jwt
from dotenv import load_dotenv
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

ADMIN_USERNAME = os.getenv("ADMIN_USERNAME")
ADMIN_PASSWORD_HASH = os.getenv("ADMIN_PASSWORD_HASH")
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")

JWT_ALGORITHM = "HS256"
TOKEN_EXPIRES_HOURS = 12

bearer_scheme = HTTPBearer()


def verify_admin_credentials(username: str, password: str) -> bool:
    """True if the given username/password match the configured admin login."""
    if not ADMIN_USERNAME or not ADMIN_PASSWORD_HASH:
        raise RuntimeError(
            "ADMIN_USERNAME / ADMIN_PASSWORD_HASH are missing. "
            "Add them to the project-root .env file."
        )

    if username != ADMIN_USERNAME:
        return False

    return bcrypt.checkpw(
        password.encode("utf-8"),
        ADMIN_PASSWORD_HASH.encode("utf-8"),
    )


def create_access_token(username: str) -> str:
    """Issue a signed JWT for a successfully-authenticated admin."""
    if not JWT_SECRET_KEY:
        raise RuntimeError("JWT_SECRET_KEY is missing. Add it to the project-root .env file.")

    expires_at = datetime.now(timezone.utc) + timedelta(hours=TOKEN_EXPIRES_HOURS)
    payload = {"sub": username, "exp": expires_at}
    return jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)


def get_current_admin(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(bearer_scheme)],
) -> str:
    """
    FastAPI dependency that protects a route: raises 401 unless the request
    carries a valid, unexpired token issued by create_access_token above.
    Returns the admin username on success, so a route can use it if needed.
    """
    if not JWT_SECRET_KEY:
        raise RuntimeError("JWT_SECRET_KEY is missing. Add it to the project-root .env file.")

    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired, please log in again.",
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        )

    return payload["sub"]
