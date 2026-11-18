import secrets
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, status, Response
from sqlalchemy.orm import Session
from app.models.db_models import get_db, DBUser
from app.models.schemas import (
    UserRegister, UserLogin, UserOut, PasswordResetRequest, PasswordResetConfirm,
    UserUpdate
)
from app.repositories.database import repo
from app.core.security import verify_password, hash_password
from app.core.auth import create_access_token, get_current_user
from app.core.config import settings
from app.services.email_service import EmailDeliveryError, EmailNotConfigured, EmailService

router = APIRouter()

def _set_session_cookie(response: Response, user: DBUser) -> str:
    access_token = create_access_token(
        data={"sub": user.id, "email": user.email, "ver": user.token_version}
    )
    response.set_cookie(
        key="savemyit_session",
        value=access_token,
        httponly=True,
        samesite="none" if settings.is_production else "lax",
        secure=settings.is_production,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )
    return access_token

@router.post("/register")
def register(payload: UserRegister, response: Response, db: Session = Depends(get_db)):
    existing = repo.get_user_by_email(db, payload.email)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An account with this email address already exists."
        )
    if payload.username:
        existing_u = repo.get_user_by_username(db, payload.username)
        if existing_u:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This username is already taken. Please choose another."
            )
            
    user = repo.create_user(
        db,
        email=payload.email,
        password=payload.password,
        full_name=payload.full_name,
        display_name=payload.display_name or payload.full_name,
        username=payload.username
    )
    access_token = _set_session_cookie(response, user)

    result = {
        "status": "success",
        "message": "Account created successfully.",
        "user": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "display_name": user.display_name,
            "username": user.username,
            "avatar_url": user.avatar_url
        },
    }
    if not settings.is_production:
        result["access_token"] = access_token
    return result

@router.post("/sign-in")
def sign_in(payload: UserLogin, response: Response, db: Session = Depends(get_db)):
    user = repo.get_user_by_email_or_username(db, payload.email_or_username)
    if not user or not verify_password(payload.password, user.hashed_password):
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

    result = {
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "display_name": user.display_name or user.full_name,
            "username": user.username,
            "avatar_url": user.avatar_url
        }
    }
    if not settings.is_production:
        result["access_token"] = access_token
    return result

@router.post("/sign-out")
def sign_out(
    response: Response,
    user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user.token_version = (user.token_version or 0) + 1
    db.commit()
    response.delete_cookie(
        key="savemyit_session",
        httponly=True,
        samesite="none" if settings.is_production else "lax",
        secure=settings.is_production,
    )
    return {"status": "success", "message": "Signed out successfully."}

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
        return {
            "status": "success",
            "message": "Account settings updated.",
            "user": {
                "id": updated.id,
                "email": updated.email,
                "full_name": updated.full_name,
                "display_name": updated.display_name,
                "username": updated.username,
                "avatar_url": updated.avatar_url
            }
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/password-reset-request")
def request_password_reset(payload: PasswordResetRequest, db: Session = Depends(get_db)):
    if settings.is_production and not EmailService.is_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Password reset email is not configured. Set "
                + ", ".join(EmailService.missing_configuration())
                + " in the backend service environment."
            )
        )

    user = repo.get_user_by_email(db, payload.email)
    if user:
        token = "rst_" + secrets.token_urlsafe(24)
        user.password_reset_token = token
        user.password_reset_expires = datetime.now(timezone.utc) + timedelta(hours=1)
        db.commit()
        try:
            email_dispatch = EmailService.send_password_reset_email(payload.email, token)
        except (EmailNotConfigured, EmailDeliveryError) as exc:
            user.password_reset_token = None
            user.password_reset_expires = None
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=(
                    "Password reset email could not be sent. Check the SMTP configuration "
                    "in the backend service environment and try again."
                )
            ) from exc
    else:
        email_dispatch = {}

    result = {
        "status": "success",
        "message": "If this email is registered, a password reset link has been dispatched.",
    }
    if not settings.is_production and user:
        result["dev_reset_link"] = email_dispatch["dev_url"]
        result["dev_token"] = email_dispatch["token"]
    return result

@router.post("/password-reset-confirm")
def confirm_password_reset(payload: PasswordResetConfirm, db: Session = Depends(get_db)):
    user = db.query(DBUser).filter(DBUser.password_reset_token == payload.token).first()
    if not user or not user.password_reset_expires:
        raise HTTPException(status_code=400, detail="Invalid or expired reset token.")
    expires = user.password_reset_expires
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires <= datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Invalid or expired reset token.")
    user.hashed_password = hash_password(payload.new_password)
    user.password_reset_token = None
    user.password_reset_expires = None
    db.commit()
    return {"status": "success", "message": "Password has been successfully updated. You may now sign in."}
