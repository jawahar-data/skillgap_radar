from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import get_current_user, is_user_premium
from app.models.subscription import Subscription, SubscriptionPlan
from app.models.system import AuditLog, Notification
from app.models.user import User
from app.schemas.auth import MessageResponse
from app.schemas.domain import SubscriptionPlanOut, SubscriptionStatusOut, SubscriptionVerifyRequest

router = APIRouter(prefix="/subscriptions", tags=["Subscriptions"])


@router.get("/plans", response_model=list[SubscriptionPlanOut])
def list_plans(db: Session = Depends(get_db)):
    return list(
        db.scalars(select(SubscriptionPlan).where(SubscriptionPlan.is_active.is_(True)).order_by(SubscriptionPlan.price)).all()
    )


@router.get("/status", response_model=SubscriptionStatusOut)
def get_subscription_status(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    settings = get_settings()
    premium = is_user_premium(db, user)
    sub = db.scalar(
        select(Subscription)
        .where(Subscription.user_id == user.id)
        .order_by(Subscription.created_at.desc())
    )
    if not sub:
        return SubscriptionStatusOut(
            is_premium=premium,
            plan_code="free",
            plan_name="Free",
            status="active",
            provider="system",
            billing_env=settings.billing_env,
        )
    plan = db.get(SubscriptionPlan, sub.plan_id)
    return SubscriptionStatusOut(
        is_premium=premium,
        plan_code=plan.code if plan else "free",
        plan_name=plan.name if plan else "Free",
        status=sub.status,
        provider=sub.provider,
        starts_at=sub.starts_at,
        expires_at=sub.expires_at,
        grace_until=sub.grace_until,
        auto_renew=sub.auto_renew,
        billing_env=settings.billing_env,
    )


@router.post("/verify", response_model=SubscriptionStatusOut)
def verify_purchase(
    payload: SubscriptionVerifyRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Server-side subscription verification. No real charges in sandbox mode."""
    settings = get_settings()
    plan = db.scalar(select(SubscriptionPlan).where(SubscriptionPlan.code == payload.plan_code))
    if not plan or not plan.is_active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subscription plan not found.")

    # Prevent duplicate purchase token reuse across different users
    existing_tok = db.scalar(select(Subscription).where(Subscription.purchase_token == payload.purchase_token))
    if existing_tok and existing_tok.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Purchase token already redeemed.")
    if existing_tok and existing_tok.user_id == user.id:
        return get_subscription_status(user=user, db=db)

    if settings.billing_env == "google_play":
        if payload.provider != "google_play" or not settings.google_play_service_account_json:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Google Play Billing server verification is not configured on this environment.",
            )
        # In production, call Google Play Developer API `purchases.subscriptionsv2.get` here
        # using google-api-python-client and the service account JSON before activating.
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Wire google-api-python-client Play Developer API credentials for live Google Play verification.",
        )

    # Block free sandbox self-upgrades for regular users in production!
    if settings.is_production and user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Paid subscriptions are processed via Google Play Billing. Free sandbox upgrades are disabled in production.",
        )

    # Sandbox / development testing mode — never charges real money
    if not payload.purchase_token.startswith(("sandbox_", "test_")):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="In sandbox mode, test purchase tokens must begin with 'sandbox_' or 'test_'.",
        )

    days = 365 if plan.billing_period == "annual" else 30
    now = datetime.now(timezone.utc)
    sub = Subscription(
        user_id=user.id,
        plan_id=plan.id,
        status="active",
        provider="sandbox",
        purchase_token=payload.purchase_token,
        starts_at=now,
        expires_at=now + timedelta(days=days),
        grace_until=now + timedelta(days=days + 3),
        auto_renew=False,
    )
    db.add(sub)
    db.add(
        Notification(
            user_id=user.id,
            category="subscription_updates",
            title=f"{plan.name} Activated (Sandbox)",
            body=f"Your test subscription to {plan.name} is active until {(now + timedelta(days=days)).date()}. No real payment was charged.",
        )
    )
    db.add(
        AuditLog(
            actor_user_id=user.id,
            action="subscription.verify_sandbox",
            resource_type="subscription",
            resource_id=plan.code,
        )
    )
    db.commit()
    return get_subscription_status(user=user, db=db)


@router.post("/restore", response_model=SubscriptionStatusOut)
def restore_purchases(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return get_subscription_status(user=user, db=db)


@router.post("/webhook", response_model=MessageResponse)
def billing_webhook(
    event: dict,
    x_webhook_secret: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    if settings.google_play_webhook_secret and x_webhook_secret != settings.google_play_webhook_secret:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid webhook secret.")

    token = event.get("purchase_token")
    new_status = event.get("status")
    allowed = {"active", "grace_period", "cancelled", "expired", "refunded"}
    if not token or new_status not in allowed:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid webhook payload.")

    sub = db.scalar(select(Subscription).where(Subscription.purchase_token == token))
    if not sub:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subscription not found.")

    sub.status = new_status
    if new_status in ("cancelled", "expired", "refunded"):
        sub.auto_renew = False
    db.add(
        AuditLog(
            actor_user_id=None,
            action=f"subscription.webhook.{new_status}",
            resource_type="subscription",
            resource_id=str(sub.id),
        )
    )
    db.commit()
    return MessageResponse(message=f"Subscription status updated to {new_status}.")
