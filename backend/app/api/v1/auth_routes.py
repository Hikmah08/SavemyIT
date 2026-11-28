import hashlib
import logging
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.core.auth import SESSION_COOKIE_NAME, create_access_token, get_current_user
from app.core.config import settings
from app.core.rate_limit import client_ip, enforce_rate_limit
from app.core.security import hash_password, verify_password
from app.models.db_models import DBUser, get_db
from app.models.schemas import (
    PasswordResetConfirm, PasswordResetRequest, UserLogin, UserOut, UserRegister, UserUpdate,
)
from app.repositories.database import DuplicateAccountError, repo
from app.services.email_service import EmailDeliveryError, EmailNotConfigured, EmailService

router = APIRouter()
logger = logging.getLogger("savemyit.auth")

RESET_TOKEN_TTL = timedelta(hours=1)
# Per-IP limits are deliberately generous: behind a reverse proxy every client can share
# one address unless uvicorn runs with --proxy-headers/--forwarded-allow-ips. The tight
# brute-force limits are per account identifier (sign-in) and per email (reset).
# Used to equalise sign-in timing when the account does not exist.
_DUMMY_PASSWORD_HASH = hash_password(secrets.token_urlsafe(16))


def hash_reset_token(token: str) -> str:
    """Reset tokens are stored only as SHA-256 digests so a database leak cannot reset passwords."""
    return "sha256:" + hashlib.sha256(token.encode("utf-8")).hexdigest()


def _cookie_options() -> dict:
    return {
        "httponly": True,
        "samesite": "none" if settings.is_production else "lax",
        "secure": settings.is_production,
        "path": "/",
    }


def _set_session_cookie(response: Response, user: DBUser) -> str:
    access_token = create_access_token(data={"sub": user.id, "ver": user.token_version or 0})
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=access_token,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        **_cookie_options(),
    )
    return access_token


def _user_summary(user: DBUser) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "display_name": user.display_name or user.full_name,
        "username": user.username,
        "avatar_url": user.avatar_url,
    }


@router.post("/register")
def register(payload: UserRegister, request: Request, response: Response, db: Session = Depends(get_db)):
    enforce_rate_limit(f"register:{client_ip(request)}", limit=100, window_seconds=3600)
    if repo.get_user_by_email(db, payload.email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An account with this email address already exists."
        )
    if payload.username and repo.get_user_by_username(db, payload.username):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This username is already taken. Please choose another."
        )

    try:
        user = repo.create_user(
            db,
            email=payload.email,
            password=payload.password,
            full_name=payload.full_name,
            display_name=(payload.display_name or "").strip() or payload.full_name,
            username=payload.username,
        )
    except DuplicateAccountError as exc:
        # Lost a race with a concurrent registration for the same email/username.
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    access_token = _set_session_cookie(response, user)

    result = {
        "status": "success",
        "message": "Account created successfully.",
        "user": _user_summary(user),
    }
    if not settings.is_production:
        result["access_token"] = access_token
    return result


@router.post("/sign-in")
def sign_in(payload: UserLogin, request: Request, response: Response, db: Session = Depends(get_db)):
    identifier = payload.email_or_username.strip().lower()
    enforce_rate_limit(f"sign-in:ip:{client_ip(request)}", limit=300, window_seconds=300)
    enforce_rate_limit(f"sign-in:id:{identifier}", limit=10, window_seconds=300)

    user = repo.get_user_by_email_or_username(db, identifier)
    password_ok = verify_password(payload.password, user.hashed_password if user else _DUMMY_PASSWORD_HASH)
    if not user or not password_ok:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email/username or password."
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated."
        )

    access_token = _set_session_cookie(response, user)
    result = {"token_type": "bearer", "user": _user_summary(user)}
    if not settings.is_production:
        result["access_token"] = access_token
    return result


@router.post("/sign-out")
def sign_out(
    response: Response,
    user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Bumping the token version revokes every outstanding session token for this user.
    user.token_version = (user.token_version or 0) + 1
    db.commit()
    response.delete_cookie(key=SESSION_COOKIE_NAME, **_cookie_options())
    return {"status": "success", "message": "Signed out of all sessions."}


@router.get("/me", response_model=UserOut)
def get_current_user_profile(user: DBUser = Depends(get_current_user)):
    return user


@router.put("/account")
def update_account(
    updates: UserUpdate,
    user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        updated = repo.update_user_account(db, user.id, updates)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {
        "status": "success",
        "message": "Account settings updated.",
        "user": _user_summary(updated),
    }


@router.post("/password-reset-request")
def request_password_reset(payload: PasswordResetRequest, request: Request, db: Session = Depends(get_db)):
    enforce_rate_limit(f"reset-request:ip:{client_ip(request)}", limit=100, window_seconds=3600)
    enforce_rate_limit(f"reset-request:email:{payload.email.lower()}", limit=3, window_seconds=3600)
    if settings.is_production and not EmailService.is_configured():
        # Variable names (never values) are reported so operators can fix the deployment.
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Password reset email is not configured. Set "
                + ", ".join(EmailService.missing_configuration())
                + " in the backend service environment."
            )
        )

    user = repo.get_user_by_email(db, payload.email)
    email_dispatch: dict = {}
    if user:
        token = "rst_" + secrets.token_urlsafe(32)
        user.password_reset_token = hash_reset_token(token)
        user.password_reset_expires = datetime.now(timezone.utc) + RESET_TOKEN_TTL
        db.commit()
        try:
            email_dispatch = EmailService.send_password_reset_email(user.email, token)
        except (EmailNotConfigured, EmailDeliveryError) as exc:
            user.password_reset_token = None
            user.password_reset_expires = None
            db.commit()
            logger.error("Password reset email delivery failed: %s", type(exc).__name__)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Password reset email could not be sent. Please try again later."
            ) from exc

    result = {
        "status": "success",
        "message": "If this email is registered, a password reset link has been dispatched.",
    }
    if not settings.is_production and email_dispatch.get("dev_url"):
        result["dev_reset_link"] = email_dispatch["dev_url"]
        result["dev_token"] = email_dispatch["token"]
    return result


@router.post("/password-reset-confirm")
def confirm_password_reset(payload: PasswordResetConfirm, request: Request, db: Session = Depends(get_db)):
    enforce_rate_limit(f"reset-confirm:ip:{client_ip(request)}", limit=100, window_seconds=3600)
    user = (
        db.query(DBUser)
        .filter(DBUser.password_reset_token == hash_reset_token(payload.token))
        .with_for_update()
        .first()
    )
    if not user or not user.password_reset_expires:
        raise HTTPException(status_code=400, detail="Invalid or expired reset token.")
    expires = user.password_reset_expires
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires <= datetime.now(timezone.utc):
        user.password_reset_token = None
        user.password_reset_expires = None
        db.commit()
        raise HTTPException(status_code=400, detail="Invalid or expired reset token.")
    user.hashed_password = hash_password(payload.new_password)
    # Single use, and every existing session is revoked after a password reset.
    user.password_reset_token = None
    user.password_reset_expires = None
    user.token_version = (user.token_version or 0) + 1
    db.commit()
    return {"status": "success", "message": "Password has been successfully updated. You may now sign in."}
