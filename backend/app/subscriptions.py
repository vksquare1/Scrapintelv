"""The market data plan: 30 days for each payment.

active    paid, and due again at the end of the period
ending    cancelled, but usable until the end of the paid period
expired   the period ended and the next payment is due
none      never subscribed, or cancelled and ended

Nothing is charged automatically: without a payment provider the buyer starts every payment.
"""

from datetime import timedelta

from sqlalchemy.orm import Session

from . import mailer, payments
from .accounts import audit
from .config import Settings
from .db import now
from .errors import AppError
from .models import PlatformSettings, Subscription, User

PERIOD = timedelta(days=30)


def state(subscription: Subscription | None) -> str:
    if not subscription:
        return "none"
    if subscription.until > now():
        return "active" if subscription.renews else "ending"
    return "expired" if subscription.renews else "none"


def price(db: Session) -> int:
    return db.get(PlatformSettings, 1).plan_cents


def of(db: Session, buyer: User) -> Subscription | None:
    return db.get(Subscription, buyer.id)


def require(db: Session, buyer: User) -> None:
    if state(of(db, buyer)) not in ("active", "ending"):
        raise AppError(402, "subscriptionRequired")


def pay(
    db: Session, settings: Settings, buyer: User, succeeded: bool, seen_cents: int
) -> Subscription | None:
    subscription = of(db, buyer)
    if state(subscription) in ("active", "ending"):  # A repeated request must not charge twice.
        return subscription
    if seen_cents != price(db):  # Nobody pays another amount than the one on their screen.
        raise AppError(409, "priceChanged")
    payments.record(db, buyer, "subscription", seen_cents, succeeded)
    if succeeded:
        subscription = subscription or Subscription(user_id=buyer.id)
        subscription.until, subscription.renews = now() + PERIOD, True
        db.add(subscription)
        mailer.subscription_started(db, settings, buyer, subscription.until)
    audit(db, buyer, "subscription.paid" if succeeded else "subscription.payment_failed", buyer.id)
    db.commit()
    return subscription


def set_renewal(db: Session, buyer: User, renews: bool) -> Subscription:
    subscription = of(db, buyer)
    current = state(subscription)
    if current not in (("ending", "active") if renews else ("active", "ending", "expired")):
        raise AppError(409, "stateConflict")
    if subscription.renews != renews:
        subscription.renews = renews
        audit(db, buyer, "subscription.resumed" if renews else "subscription.cancelled", buyer.id)
        db.commit()
    return subscription
