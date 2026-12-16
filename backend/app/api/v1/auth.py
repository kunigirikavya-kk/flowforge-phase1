from datetime import datetime, timedelta, timezone
import re

from fastapi import APIRouter, Depends, HTTPException, Response, Cookie, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Organization, OrganizationMembership, RefreshToken, PasswordResetToken, User
from app.schemas_auth import (
    RegisterRequest, LoginRequest, TokenResponse, UserRead, ForgotPasswordRequest,
    ResetPasswordRequest, ChangePasswordRequest,
)
from app.core.security import (
    hash_password, verify_password, create_access_token, random_token, token_hash,
)
from app.config import settings
from app.api.dependencies import get_current_user

router = APIRouter(prefix="/auth", tags=["Authentication"])
REFRESH_COOKIE = "flowforge_refresh"

def slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") or "organization"

def set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        REFRESH_COOKIE, token, httponly=True, secure=False,
        samesite="lax", max_age=settings.refresh_token_days * 86400,
        path="/api/v1/auth",
    )

@router.post("/register", response_model=UserRead, status_code=201)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    if db.scalar(select(User).where(User.email == payload.email.lower())):
        raise HTTPException(409, "A user with this email already exists")
    slug = slugify(payload.organization_name)
    base_slug = slug
    suffix = 2
    while db.scalar(select(Organization).where(Organization.slug == slug)):
        slug = f"{base_slug}-{suffix}"
        suffix += 1
    org = Organization(name=payload.organization_name, slug=slug)
    db.add(org)
    db.flush()
    user = User(
        email=payload.email.lower(), full_name=payload.full_name,
        password_hash=hash_password(payload.password), role="admin",
        organization_id=org.id, is_active=True,
    )
    db.add(user)
    db.flush()
    db.add(OrganizationMembership(organization_id=org.id, user_id=user.id, role="admin"))
    db.commit()
    db.refresh(user)
    return user

@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, response: Response, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(401, "Invalid email or password")
    refresh = random_token()
    db.add(RefreshToken(
        user_id=user.id, token_hash=token_hash(refresh),
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_days),
    ))
    db.commit()
    set_refresh_cookie(response, refresh)
    access = create_access_token(user.id, user.organization_id, user.role)
    return TokenResponse(access_token=access, expires_in=settings.access_token_minutes * 60)

@router.post("/refresh", response_model=TokenResponse)
def refresh(response: Response, flowforge_refresh: str | None = Cookie(default=None), db: Session = Depends(get_db)):
    if not flowforge_refresh:
        raise HTTPException(401, "Refresh token required")
    digest = token_hash(flowforge_refresh)
    stored = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == digest))
    now = datetime.now(timezone.utc)
    if stored is None or stored.revoked_at is not None or stored.expires_at <= now:
        raise HTTPException(401, "Refresh token is invalid or expired")
    user = db.get(User, stored.user_id)
    if user is None or not user.is_active:
        raise HTTPException(401, "Inactive or unknown user")
    stored.revoked_at = now
    replacement = random_token()
    stored.replaced_by_hash = token_hash(replacement)
    db.add(RefreshToken(
        user_id=user.id, token_hash=token_hash(replacement),
        expires_at=now + timedelta(days=settings.refresh_token_days),
    ))
    db.commit()
    set_refresh_cookie(response, replacement)
    access = create_access_token(user.id, user.organization_id, user.role)
    return TokenResponse(access_token=access, expires_in=settings.access_token_minutes * 60)

@router.post("/logout")
def logout(response: Response, flowforge_refresh: str | None = Cookie(default=None), db: Session = Depends(get_db)):
    if flowforge_refresh:
        stored = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash(flowforge_refresh)))
        if stored and stored.revoked_at is None:
            stored.revoked_at = datetime.now(timezone.utc)
            db.commit()
    response.delete_cookie(REFRESH_COOKIE, path="/api/v1/auth")
    return {"detail": "Logged out"}

@router.get("/me", response_model=UserRead)
def me(user: User = Depends(get_current_user)):
    return user

@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user:
        token = random_token()
        db.add(PasswordResetToken(
            user_id=user.id, token_hash=token_hash(token),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        ))
        db.commit()
        # Development-safe response. An email provider can deliver this token in later phases.
    return {"detail": "If the account exists, password reset instructions have been sent"}

@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    stored = db.scalar(select(PasswordResetToken).where(
        PasswordResetToken.token_hash == token_hash(payload.token)
    ))
    if stored is None or stored.used_at is not None or stored.expires_at <= datetime.now(timezone.utc):
        raise HTTPException(400, "Reset token is invalid or expired")
    user = db.get(User, stored.user_id)
    user.password_hash = hash_password(payload.new_password)
    stored.used_at = datetime.now(timezone.utc)
    db.commit()
    return {"detail": "Password reset successfully"}

@router.post("/change-password")
def change_password(payload: ChangePasswordRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(400, "Current password is incorrect")
    user.password_hash = hash_password(payload.new_password)
    db.commit()
    return {"detail": "Password changed successfully"}
