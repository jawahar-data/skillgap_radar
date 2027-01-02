from __future__ import annotations

import logging
import secrets
import smtplib
import threading
import uuid
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

import httpx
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
    FirebaseAuthRequest,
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
logger = logging.getLogger(__name__)

# Stores hashed OTPs for not-yet-registered emails (zero DB schema change required).
_pending_otp_lock = threading.Lock()
_pending_email_otps: dict[str, tuple[str, datetime]] = {}


def _send_otp_email(to_email: str, otp_code: str) -> bool:
    """Deliver 6-digit OTP via Mailjet HTTPS API, Brevo HTTPS API, Resend HTTPS API, or SMTP fallback.
    Render's free tier blocks outbound SMTP ports (25/465/587), so HTTPS APIs are preferred.
    """
    settings = get_settings()
    subject = f"Your SkillGap Radar Verification Code: {otp_code}"
    text_body = (
        f"Your 6-digit email verification code is: {otp_code}\n\n"
        "This code expires in 10 minutes. Do not share it with anyone."
    )
    sender = settings.smtp_from_email.strip()

    # 1. Mailjet HTTPS API v3.1 (port 443 — free 200/day to ANY user, no custom domain needed!)
    if settings.mailjet_configured:
        try:
            resp = httpx.post(
                "https://api.mailjet.com/v3.1/send",
                auth=(settings.mailjet_api_key.strip(), settings.mailjet_api_secret.strip()),
                json={
                    "Messages": [
                        {
                            "From": {"Email": sender, "Name": "SkillGap Radar AI"},
                            "To": [{"Email": to_email}],
                            "Subject": subject,
                            "TextPart": text_body,
                        }
                    ]
                },
                timeout=12.0,
            )
            if 200 <= resp.status_code < 300:
                return True
            logger.error("Mailjet OTP send failed with HTTP %s: %s", resp.status_code, resp.text[:250])
            return False
        except Exception as exc:
            logger.error("Mailjet OTP request error: %s", type(exc).__name__)
            return False

    # 2. Brevo HTTPS API (port 443 — works on Render free tier!)
    if settings.brevo_api_key:
        try:
            resp = httpx.post(
                "https://api.brevo.com/v3/smtp/email",
                headers={"api-key": settings.brevo_api_key.strip(), "accept": "application/json"},
                json={
                    "sender": {"name": "SkillGap Radar AI", "email": sender},
                    "to": [{"email": to_email}],
                    "subject": subject,
                    "textContent": text_body,
                },
                timeout=12.0,
            )
            if 200 <= resp.status_code < 300:
                return True
            logger.error("Brevo OTP send failed with HTTP %s: %s", resp.status_code, resp.text[:200])
            return False
        except Exception as exc:
            logger.error("Brevo OTP request error: %s", type(exc).__name__)
            return False

    # 2. Resend HTTPS API (port 443 — works on Render free tier!)
    if settings.resend_api_key:
        try:
            resp = httpx.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {settings.resend_api_key.strip()}"},
                json={
                    "from": sender,
                    "to": [to_email],
                    "subject": subject,
                    "text": text_body,
                },
                timeout=12.0,
            )
            if 200 <= resp.status_code < 300:
                return True
            logger.error("Resend OTP send failed with HTTP %s: %s", resp.status_code, resp.text[:200])
            return False
        except Exception as exc:
            logger.error("Resend OTP request error: %s", type(exc).__name__)
            return False

    # 3. SMTP fallback (works locally / paid hosts allowing ports 465/587)
    if not settings.smtp_configured:
        logger.warning("No email provider configured (set BREVO_API_KEY, RESEND_API_KEY, or SMTP_*).")
        return False
    try:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = sender
        msg["To"] = to_email
        msg.set_content(text_body)
        if settings.smtp_port == 465:
            with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
                smtp.login(settings.smtp_user, settings.smtp_password)
                smtp.send_message(msg)
        else:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
                smtp.starttls()
                smtp.login(settings.smtp_user, settings.smtp_password)
                smtp.send_message(msg)
        return True
    except Exception as exc:
        logger.error("SMTP OTP send failed (%s): %s", settings.smtp_host, type(exc).__name__)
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
    if not settings.email_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Real-time email OTP service is not configured. Please set BREVO_API_KEY, RESEND_API_KEY, or SMTP credentials on the server.",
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


def _verify_firebase_id_token(id_token: str) -> dict:
    """Verify a Firebase ID token directly with Google Identity Toolkit (HTTPS).
    Rejects invalid, expired, or forged tokens — never trusts client-supplied email/uid.
    """
    settings = get_settings()
    if not settings.firebase_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Firebase Auth is not configured on the server yet.",
        )
    try:
        resp = httpx.post(
            f"https://identitytoolkit.googleapis.com/v1/accounts:lookup?key={settings.firebase_web_api_key.strip()}",
            json={"idToken": id_token},
            timeout=12.0,
        )
    except Exception as exc:
        logger.error("Firebase lookup request failed: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not verify your login with Firebase right now. Please try again.",
        )
    if resp.status_code != 200:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired Firebase authentication token.",
        )
    users = resp.json().get("users") or []
    if not users:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Firebase account not found.",
        )
    return users[0]


@router.get("/firebase-config")
def get_firebase_client_config():
    """Public Firebase client configuration served from environment variables."""
    settings = get_settings()
    if not settings.firebase_configured:
        return {"enabled": False}
    return {
        "enabled": True,
        "apiKey": settings.firebase_web_api_key.strip(),
        "authDomain": (settings.firebase_auth_domain.strip() or f"{settings.firebase_project_id.strip()}.firebaseapp.com"),
        "projectId": settings.firebase_project_id.strip(),
    }


@router.post("/firebase", response_model=TokenResponse)
def login_with_firebase(payload: FirebaseAuthRequest, db: Session = Depends(get_db)):
    """Exchange a Google-verified Firebase ID token (Google Sign-In or verified Email/Password)
    for SkillGap Radar JWT tokens. Creates a verified Free account on first login.
    """
    settings = get_settings()
    fb_user = _verify_firebase_id_token(payload.id_token)
    email = str(fb_user.get("email") or "").lower().strip()
    fb_uid = str(fb_user.get("localId") or "").strip()
    email_verified = bool(fb_user.get("emailVerified"))

    if not email or not fb_uid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Firebase account must include an email address.",
        )
    if not email_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Please verify your email address using the link sent to your inbox, then sign in again.",
        )

    user = db.scalar(select(User).where(func.lower(User.email) == email))
    if user:
        if not user.is_active:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account is disabled.")
        if not user.google_sub:
            user.google_sub = f"fb:{fb_uid}"
        if not user.is_verified:
            user.is_verified = True
        db.add(AuditLog(actor_user_id=user.id, action="auth.firebase_login", resource_type="user", resource_id=str(user.id)))
    else:
        raw_name = (payload.full_name or fb_user.get("displayName") or email.split("@")[0]).strip()
        full_name = raw_name[:140] or "Learner"
        # Ensure unique full_name if another user already picked the exact display name
        if db.scalar(select(User).where(func.lower(User.full_name) == full_name.lower())):
            suffix = secrets.token_hex(2)
            full_name = f"{full_name[:134]}_{suffix}"

        user = User(
            email=email,
            # Random unguessable hash — Firebase-only users authenticate via Google/Firebase token
            password_hash=hash_password(secrets.token_urlsafe(32)),
            full_name=full_name,
            country="India",
            preferred_language="English",
            role="user",
            is_verified=True,
            is_active=True,
            google_sub=f"fb:{fb_uid}",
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
        db.add(AuditLog(actor_user_id=user.id, action="auth.firebase_register", resource_type="user", resource_id=str(user.id)))

    db.commit()
    db.refresh(user)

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
