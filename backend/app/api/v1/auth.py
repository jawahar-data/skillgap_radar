from __future__ import annotations

import secrets
import smtplib
import threading
import uuid
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import get_current_user, is_user_premium
from app.core.security import (
    create_access_token,
    create_refresh_token,
    create_token,
    decode_token,
    generate_opaque_token,
    hash_opaque_token,
    hash_password,
    verify_password,
)
from app.models.subscription import Subscription, SubscriptionPlan
from app.models.system import AuditLog, NotificationPreference
from app.models.user import AuthTokenRecord, User, UserProfile
from app.schemas.auth import (
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    RefreshRequest,
    RegisterRequest,
    RequestOtpRequest,
    RequestOtpResponse,
    ResetPasswordRequest,
    TokenResponse,
    UserSummary,
    VerifyEmailRequest,
    VerifyOtpRequest,
    VerifyOtpResponse,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])

# Stores hashed OTPs for not-yet-registered emails (zero DB schema change required).
_pending_otp_lock = threading.Lock()
_pending_email_otps: dict[str, tuple[str, datetime]] = {}


def _send_otp_email(to_email: str, otp_code: str) -> bool:
    settings = get_settings()
    if not settings.smtp_configured:
        return False
    try:
        msg = EmailMessage()
        msg["Subject"] = f"Your SkillGap Radar Verification Code: {otp_code}"
        msg["From"] = settings.smtp_from_email
        msg["To"] = to_email
        msg.set_content(
            f"Your 6-digit email verification code is: {otp_code}\n\n"
            "This code expires in 10 minutes. Do not share it with anyone."
        )
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
            smtp.starttls()
            smtp.login(settings.smtp_user, settings.smtp_password)
            smtp.send_message(msg)
        return True
    except Exception:
        return False


def _validate_otp_proof(token: str, expected_email: str) -> bool:
    try:
        decoded = decode_token(token, expected_type="otp_verified")
        return str(decoded.get("sub", "")).lower().strip() == expected_email.lower().strip()
    except jwt.PyJWTError:
        return False


def _user_summary(db: Session, user: User) -> UserSummary:
    return UserSummary(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        country=user.country,
        preferred_language=user.preferred_language,
        role=user.role,
        is_verified=user.is_verified,
        is_premium=is_user_premium(db, user),
        created_at=user.created_at,
    )


@router.post("/request-otp", response_model=RequestOtpResponse)
def request_email_otp(payload: RequestOtpRequest, db: Session = Depends(get_db)):
    settings = get_settings()
    email = payload.email.lower().strip()
    if not settings.smtp_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Real-time email OTP service is not configured. Please set SMTP_HOST, SMTP_USER, SMTP_PASSWORD, and SMTP_FROM_EMAIL on the server.",
        )

    user = db.scalar(select(User).where(func.lower(User.email) == email))
    otp_code = f"{secrets.randbelow(900000) + 100000}"
    otp_hash = hash_opaque_token(f"{email}:{otp_code}")
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=10)

    smtp_sent = _send_otp_email(email, otp_code)
    if not smtp_sent:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not deliver the verification email right now. Please verify your email address and try again.",
        )

    if user:
        db.add(
            AuthTokenRecord(
                user_id=user.id,
                token_hash=otp_hash,
                purpose="email_otp",
                expires_at=expires_at,
            )
        )
        db.commit()
    else:
        with _pending_otp_lock:
            # Prune expired OTP entries to prevent unbounded memory growth
            expired = [k for k, (_h, exp) in _pending_email_otps.items() if exp < now]
            for k in expired:
                _pending_email_otps.pop(k, None)
            _pending_email_otps[email] = (otp_hash, expires_at)

    return RequestOtpResponse(
        message=f"A 6-digit verification code has been sent to {email}.",
        email_exists=bool(user),
        smtp_sent=True,
        expires_in_minutes=10,
    )


@router.post("/verify-otp", response_model=VerifyOtpResponse)
def verify_email_otp(payload: VerifyOtpRequest, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    otp_hash = hash_opaque_token(f"{email}:{payload.otp}")
    now = datetime.now(timezone.utc)
    user = db.scalar(select(User).where(User.email == email))

    verified = False
    if user:
        rec = db.scalar(
            select(AuthTokenRecord).where(
                AuthTokenRecord.user_id == user.id,
                AuthTokenRecord.token_hash == otp_hash,
                AuthTokenRecord.purpose == "email_otp",
                AuthTokenRecord.used_at.is_(None),
            )
        )
        if rec:
            exp = rec.expires_at if rec.expires_at.tzinfo else rec.expires_at.replace(tzinfo=timezone.utc)
            if exp >= now:
                rec.used_at = now
                user.is_verified = True
                db.commit()
                verified = True
    else:
        with _pending_otp_lock:
            entry = _pending_email_otps.get(email)
            if entry and entry[0] == otp_hash and entry[1] >= now:
                _pending_email_otps.pop(email, None)
                verified = True

    if not verified:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired 6-digit OTP code.",
        )

    proof_token = create_token(
        subject=email,
        token_type="otp_verified",
        token_version=0,
        role="otp",
        expires_delta=timedelta(minutes=15),
    )
    return VerifyOtpResponse(
        message="Email verified! Now enter your password to continue.",
        email=email,
        email_exists=bool(user),
        otp_verified_token=proof_token,
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    settings = get_settings()
    email = payload.email.lower().strip()
    full_name = payload.full_name.strip()
    if db.scalar(select(User).where(func.lower(User.email) == email)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This email already exists. Please sign in instead.",
        )
    if db.scalar(select(User).where(func.lower(User.full_name) == full_name.lower())):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This username already exists. Please choose another name or sign in.",
        )

    otp_verified = bool(payload.otp_token and _validate_otp_proof(payload.otp_token, email))

    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        full_name=full_name,
        country=payload.country.strip(),
        preferred_language=payload.preferred_language.strip(),
        role="user",
        is_verified=otp_verified,
        is_active=True,
    )
    db.add(user)
    db.flush()

    db.add(UserProfile(user_id=user.id))
    db.add(NotificationPreference(user_id=user.id))

    free_plan = db.scalar(select(SubscriptionPlan).where(SubscriptionPlan.code == "free"))
    if free_plan:
        db.add(
            Subscription(
                user_id=user.id,
                plan_id=free_plan.id,
                status="active",
                provider="system",
                auto_renew=False,
            )
        )

    raw_verify_token = generate_opaque_token()
    db.add(
        AuthTokenRecord(
            user_id=user.id,
            token_hash=hash_opaque_token(raw_verify_token),
            purpose="verify_email",
            expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
        )
    )
    db.add(AuditLog(actor_user_id=user.id, action="auth.register", resource_type="user", resource_id=str(user.id)))
    db.commit()
    db.refresh(user)

    access = create_access_token(str(user.id), user.token_version, user.role)
    refresh = create_refresh_token(str(user.id), user.token_version, user.role)
    return TokenResponse(
        access_token=access,
        refresh_token=refresh,
        expires_in_minutes=settings.access_token_expire_minutes,
        user=_user_summary(db, user),
        # Only returned in non-production environments to simplify local testing without SMTP
        dev_verification_token=raw_verify_token if not settings.is_production else None,
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    settings = get_settings()
    identifier = payload.email.lower().strip()
    user = db.scalar(select(User).where(func.lower(User.email) == identifier))
    if not user:
        user = db.scalar(select(User).where(func.lower(User.full_name) == identifier))

    if payload.otp_token is not None:
        expected_email = user.email if user else identifier
        if not _validate_otp_proof(payload.otp_token, expected_email):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Email OTP verification expired or invalid. Please verify your email again.",
            )

    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account not found for this username or email.",
        )
    if not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect password for this account.",
        )

    db.add(AuditLog(actor_user_id=user.id, action="auth.login", resource_type="user", resource_id=str(user.id)))
    db.commit()

    return TokenResponse(
        access_token=create_access_token(str(user.id), user.token_version, user.role),
        refresh_token=create_refresh_token(str(user.id), user.token_version, user.role),
        expires_in_minutes=settings.access_token_expire_minutes,
        user=_user_summary(db, user),
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh_tokens(payload: RefreshRequest, db: Session = Depends(get_db)):
    settings = get_settings()
    try:
        decoded = decode_token(payload.refresh_token, expected_type="refresh")
        user_id = uuid.UUID(str(decoded["sub"]))
        token_ver = int(decoded.get("ver", 0))
    except (jwt.PyJWTError, ValueError, KeyError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired refresh token.")

    user = db.get(User, user_id)
    if not user or not user.is_active or user.token_version != token_ver:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired or revoked.")

    return TokenResponse(
        access_token=create_access_token(str(user.id), user.token_version, user.role),
        refresh_token=create_refresh_token(str(user.id), user.token_version, user.role),
        expires_in_minutes=settings.access_token_expire_minutes,
        user=_user_summary(db, user),
    )


@router.post("/logout", response_model=MessageResponse)
def logout(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    user.token_version += 1
    db.add(AuditLog(actor_user_id=user.id, action="auth.logout", resource_type="user", resource_id=str(user.id)))
    db.commit()
    return MessageResponse(message="Logged out successfully. Active sessions have been revoked.")


@router.post("/verify-email", response_model=MessageResponse)
def verify_email(payload: VerifyEmailRequest, db: Session = Depends(get_db)):
    th = hash_opaque_token(payload.token)
    rec = db.scalar(
        select(AuthTokenRecord).where(
            AuthTokenRecord.token_hash == th,
            AuthTokenRecord.purpose == "verify_email",
            AuthTokenRecord.used_at.is_(None),
        )
    )
    if not rec:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or already-used verification token.")
    exp = rec.expires_at if rec.expires_at.tzinfo else rec.expires_at.replace(tzinfo=timezone.utc)
    if exp < datetime.now(timezone.utc):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Verification token expired.")

    user = db.get(User, rec.user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    user.is_verified = True
    rec.used_at = datetime.now(timezone.utc)
    db.commit()
    return MessageResponse(message="Email verified successfully.")


@router.post("/forgot-password", response_model=MessageResponse)
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    settings = get_settings()
    user = db.scalar(select(User).where(User.email == payload.email.lower().strip()))
    dev_token = None
    if user and user.is_active:
        raw_tok = generate_opaque_token()
        db.add(
            AuthTokenRecord(
                user_id=user.id,
                token_hash=hash_opaque_token(raw_tok),
                purpose="reset_password",
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
            )
        )
        db.commit()
        if not settings.is_production:
            dev_token = raw_tok
    # Always return generic message to avoid account enumeration
    return MessageResponse(
        message="If that email exists, password reset instructions have been issued.",
        dev_token=dev_token,
    )


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    th = hash_opaque_token(payload.token)
    rec = db.scalar(
        select(AuthTokenRecord).where(
            AuthTokenRecord.token_hash == th,
            AuthTokenRecord.purpose == "reset_password",
            AuthTokenRecord.used_at.is_(None),
        )
    )
    if not rec:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or already-used reset token.")
    exp = rec.expires_at if rec.expires_at.tzinfo else rec.expires_at.replace(tzinfo=timezone.utc)
    if exp < datetime.now(timezone.utc):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Reset token expired.")

    user = db.get(User, rec.user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    user.password_hash = hash_password(payload.new_password)
    user.token_version += 1  # revoke all old tokens on password change
    rec.used_at = datetime.now(timezone.utc)
    db.commit()
    return MessageResponse(message="Password updated successfully. Please sign in with your new password.")
