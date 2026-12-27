import logging
import re
import smtplib
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.config import settings
from app.core.email import send_password_reset
from app.core.security import (
    create_access_token,
    hash_password,
    random_token,
    token_hash,
    verify_password,
)
from app.database import get_db
from app.models import (
    Invitation,
    Organization,
    OrganizationMembership,
    PasswordResetToken,
    RefreshToken,
    User,
)
from app.schemas_auth import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserRead,
)

logger = logging.getLogger(__name__)


class AuthValidationRoute(APIRoute):
    """Do not echo submitted passwords or reset tokens in validation responses."""
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def safe_handler(request):
            try:
                return await handler(request)
            except RequestValidationError as exc:
                raise HTTPException(422, detail=[
                    {"loc": item["loc"], "msg": item["msg"], "type": item["type"]}
                    for item in exc.errors()
                ]) from exc
        return safe_handler


router = APIRouter(prefix="/auth", tags=["Authentication"], route_class=AuthValidationRoute)
REFRESH_COOKIE = "flowforge_refresh"
# Each invalid login still performs password verification, including unknown users.
DUMMY_PASSWORD_HASH = hash_password(random_token())


def slugify(value: str) -> str:
    return (re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") or "organization")[:140]


def set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        REFRESH_COOKIE, token, httponly=True, secure=settings.refresh_cookie_secure,
        samesite="lax", max_age=settings.refresh_token_days * 86400,
        path=f"{settings.api_v1_prefix}/auth",
    )


def has_expired(expires_at: datetime, now: datetime) -> bool:
    # SQLite drops timezone information; stored timestamps are UTC.
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    return expires_at <= now


def revoke_sessions(db: Session, user_id: int, now: datetime) -> None:
    db.execute(update(RefreshToken).where(
        RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None)
    ).values(revoked_at=now))


@router.post("/register", response_model=UserRead, status_code=201)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    if db.scalar(select(User).where(User.email == payload.email)):
        raise HTTPException(409, "A user with this email already exists")
    password_hash = hash_password(payload.password)
    now = datetime.now(timezone.utc)

    if payload.invite_token:
        invitation = db.scalar(select(Invitation).where(
            Invitation.token_hash == token_hash(payload.invite_token)
        ).with_for_update())
        if (
            invitation is None
            or invitation.accepted_at is not None
            or has_expired(invitation.expires_at, now)
        ):
            raise HTTPException(400, "Invitation is invalid or has expired")
        if invitation.email.lower() != payload.email:
            raise HTTPException(400, "Invitation email does not match the registration email")
        organization = db.get(Organization, invitation.organization_id)
        if organization is None:
            raise HTTPException(400, "Invitation organization no longer exists")
        user = User(
            email=payload.email, full_name=payload.full_name,
            password_hash=password_hash, role=invitation.role,
            organization_id=organization.id, is_active=True,
        )
        db.add(user)
        db.flush()
        db.add(OrganizationMembership(
            organization_id=organization.id, user_id=user.id, role=invitation.role
        ))
        invitation.accepted_at = now
        db.commit()
        db.refresh(user)
        return user

    base_slug = slugify(payload.organization_name or "")
    # Retry an organization slug conflict or handle concurrent duplicate email
    # registrations without leaking a database error or leaving an orphan org.
    for attempt in range(3):
        slug = base_slug
        suffix = 2
        while db.scalar(select(Organization).where(Organization.slug == slug)):
            slug = f"{base_slug}-{suffix}"
            suffix += 1
        try:
            org = Organization(name=payload.organization_name, slug=slug)
            db.add(org)
            db.flush()
            user = User(
                email=payload.email, full_name=payload.full_name,
                password_hash=password_hash, role="admin",
                organization_id=org.id, is_active=True,
            )
            db.add(user)
            db.flush()
            db.add(OrganizationMembership(organization_id=org.id, user_id=user.id, role="admin"))
            db.commit()
            db.refresh(user)
            return user
        except IntegrityError:
            db.rollback()
            if db.scalar(select(User).where(User.email == payload.email)):
                raise HTTPException(409, "A user with this email already exists")
            if attempt == 2:
                raise HTTPException(409, "Could not create workspace. Please try again.")
    raise HTTPException(409, "Could not create workspace. Please try again.")


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, response: Response, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email))
    password_valid = verify_password(payload.password, user.password_hash if user else DUMMY_PASSWORD_HASH)
    if user is None or not user.is_active or not password_valid:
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
    stored = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == digest).with_for_update())
    now = datetime.now(timezone.utc)
    if stored is None or stored.revoked_at is not None or has_expired(stored.expires_at, now):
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
        stored = db.scalar(select(RefreshToken).where(
            RefreshToken.token_hash == token_hash(flowforge_refresh)
        ).with_for_update())
        if stored and stored.revoked_at is None:
            stored.revoked_at = datetime.now(timezone.utc)
            db.commit()
    response.delete_cookie(
        REFRESH_COOKIE, path=f"{settings.api_v1_prefix}/auth",
        secure=settings.refresh_cookie_secure, httponly=True, samesite="lax",
    )
    return {"detail": "Logged out"}


@router.get("/me", response_model=UserRead)
def me(user: User = Depends(get_current_user)):
    return user


@router.post("/forgot-password", status_code=202)
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    if not settings.smtp_host:
        raise HTTPException(503, "Password reset email is not configured. Contact your workspace administrator.")
    user = db.scalar(select(User).where(User.email == payload.email))
    if user and user.is_active:
        token = random_token()
        reset = PasswordResetToken(
            user_id=user.id, token_hash=token_hash(token),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        )
        db.add(reset)
        db.commit()
        try:
            send_password_reset(user.email, token)
        except (OSError, smtplib.SMTPException, RuntimeError, ValueError):
            # Return the same response whether or not the address exists.
            logger.warning("Password reset delivery failed")
            reset.used_at = datetime.now(timezone.utc)
            db.commit()
    return {"detail": "If the account exists and email delivery is available, you will receive a reset link."}


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    stored = db.scalar(select(PasswordResetToken).where(
        PasswordResetToken.token_hash == token_hash(payload.token)
    ).with_for_update())
    if stored is None or stored.used_at is not None or has_expired(stored.expires_at, now):
        raise HTTPException(400, "Reset token is invalid or expired")
    user = db.get(User, stored.user_id)
    if user is None or not user.is_active:
        raise HTTPException(400, "Reset token is invalid or expired")
    user.password_hash = hash_password(payload.new_password)
    db.execute(update(PasswordResetToken).where(
        PasswordResetToken.user_id == user.id, PasswordResetToken.used_at.is_(None)
    ).values(used_at=now))
    revoke_sessions(db, user.id, now)
    db.commit()
    return {"detail": "Password reset successfully"}


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(400, "Current password is incorrect")
    user.password_hash = hash_password(payload.new_password)
    now = datetime.now(timezone.utc)
    db.execute(update(PasswordResetToken).where(
        PasswordResetToken.user_id == user.id, PasswordResetToken.used_at.is_(None)
    ).values(used_at=now))
    revoke_sessions(db, user.id, now)
    db.commit()
    return {"detail": "Password changed successfully"}
