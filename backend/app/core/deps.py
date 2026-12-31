from __future__ import annotations

import uuid
from datetime import datetime, timezone

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_token
from app.models.subscription import Subscription, SubscriptionPlan
from app.models.user import User

bearer_scheme = HTTPBearer(auto_error=False)


def _unauthorized(detail: str = "Invalid or expired authentication credentials") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized("Authentication required")
    try:
        payload = decode_token(credentials.credentials, expected_type="access")
        user_id = uuid.UUID(str(payload["sub"]))
        token_version = int(payload.get("ver", 0))
    except (jwt.PyJWTError, ValueError, KeyError):
        raise _unauthorized()

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise _unauthorized("Account not found or deactivated")
    if user.token_version != token_version:
        raise _unauthorized("Session has been revoked; please sign in again")
    return user


def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User | None:
    if credentials is None:
        return None
    try:
        return get_current_user(credentials, db)
    except HTTPException:
        return None


def is_user_premium(db: Session, user: User) -> bool:
    """Authoritative server-side check for active premium entitlement."""
    if user.role == "admin":
        return True
    now = datetime.now(timezone.utc)
    stmt = (
        select(Subscription)
        .join(SubscriptionPlan, Subscription.plan_id == SubscriptionPlan.id)
        .where(
            Subscription.user_id == user.id,
            SubscriptionPlan.code != "free",
            Subscription.status.in_(("active", "grace_period")),
        )
        .order_by(Subscription.created_at.desc())
    )
    subs = db.scalars(stmt).all()
    for sub in subs:
        exp = sub.grace_until if sub.status == "grace_period" and sub.grace_until else sub.expires_at
        if exp is None:
            return True
        exp_utc = exp if exp.tzinfo is not None else exp.replace(tzinfo=timezone.utc)
        if exp_utc >= now:
            return True
    return False


def require_premium(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    if not is_user_premium(db, user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "message": "This feature requires a SkillGap Radar Premium subscription.",
                "code": "PREMIUM_REQUIRED",
                "upgrade_path": "/api/v1/subscriptions/plans",
            },
        )
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"message": "Administrator access required.", "code": "ADMIN_REQUIRED"},
        )
    return user
