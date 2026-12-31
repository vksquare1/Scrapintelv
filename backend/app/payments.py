"""Service fees. Simulated for now: the caller says how the payment ended and no money moves.

A real provider would start a hosted checkout, then call `record` from its verified webhook, and `refund`
would ask the provider first. The amount always comes from the server, never from the browser.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import now
from .models import Booking, Payment, User


def for_booking(db: Session, booking: Booking) -> Payment | None:
    """The payment that settled this booking, if any. Failed attempts don't count."""
    return db.scalar(
        select(Payment).where(Payment.booking_id == booking.id, Payment.status.in_(["paid", "refunded"]))
    )


def record(
    db: Session, payer: User, kind: str, amount_cents: int, succeeded: bool, booking: Booking | None = None
) -> None:
    db.add(
        Payment(
            user_id=payer.id, booking_id=booking.id if booking else None, kind=kind,
            amount_cents=amount_cents,
            status="paid" if succeeded else "failed", provider="simulated",
        )
    )  # fmt: skip


def refund(db: Session, booking: Booking) -> bool:
    payment = for_booking(db, booking)
    if not payment or payment.status != "paid":
        return False
    payment.status, payment.refunded_at = "refunded", now()
    return True
