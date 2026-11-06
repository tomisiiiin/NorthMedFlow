"""Admin login endpoint - see app/auth.py for the actual verify/token logic."""

from fastapi import APIRouter, HTTPException, status

from app.auth import create_access_token, verify_admin_credentials
from app.schemas import LoginRequest, LoginResponse

router = APIRouter()


@router.post("/login", response_model=LoginResponse)
def login(data: LoginRequest):
    if not verify_admin_credentials(data.username, data.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password.",
        )

    token = create_access_token(data.username)
    return LoginResponse(access_token=token)
