"""Emails and in-app notifications, written in the same transaction as the change that caused them.

Emails go to the local outbox. A real provider would later deliver rows from this table; callers don't change.
"""

from datetime import datetime

from sqlalchemy.orm import Session

from . import notices
from .config import Settings
from .models import Booking, OutboxEmail, User


def _queue(db: Session, user: User, subject: str, *paragraphs: str, greeting: str = "") -> None:
    if user.deleted_at:
        return
    body = "\n\n".join([greeting or f"Hello {user.name},", *paragraphs, "ScrapIntel"])
    db.add(OutboxEmail(recipient=user.email, subject=subject, body=body))


# Tokens go in the URL fragment: browsers never send it, so it stays out of server logs.
def verify_email(db: Session, settings: Settings, user: User, token: str) -> None:
    _queue(
        db, user, "Confirm your ScrapIntel email address",
        "Please confirm this email address to continue your registration:",
        f"{settings.public_url}/verify-email#token={token}",
        f"The link is valid for {settings.verify_token_hours} hours. "
        "If you did not register, ignore this email and do not open the link.",
        greeting="Hello,",  # The name was typed by someone who may not own this address.
    )  # fmt: skip


def reset_password(db: Session, settings: Settings, user: User, token: str) -> None:
    _queue(
        db, user, "Reset your ScrapIntel password",
        "Choose a new password here:",
        f"{settings.public_url}/reset-password#token={token}",
        f"The link is valid for {settings.reset_token_minutes} minutes and works once. "
        "If you did not ask for this, ignore this email; your password is unchanged.",
    )  # fmt: skip


def already_registered(db: Session, settings: Settings, user: User) -> None:
    _queue(
        db, user, "You already have a ScrapIntel account",
        "Someone tried to register with this email address, which already has an account.",
        f"Sign in: {settings.public_url}/login\nForgot your password: {settings.public_url}/forgot-password",
        "If this was not you, no action is needed.",
    )  # fmt: skip


def password_changed(db: Session, settings: Settings, user: User) -> None:
    _queue(
        db, user, "Your ScrapIntel password was changed",
        "Your password was just changed and your other sessions were signed out.",
        f"If this was not you, reset it now: {settings.public_url}/forgot-password",
    )  # fmt: skip


def application_decided(
    db: Session, settings: Settings, user: User, approved: bool, reason: str | None
) -> None:
    notices.add(db, user, "applicationApproved" if approved else "applicationRejected", "/app")
    if approved:
        _queue(
            db, user, "Your ScrapIntel application was approved",
            f"Your account is ready to use: {settings.public_url}/login",
        )  # fmt: skip
    else:
        _queue(
            db, user, "Your ScrapIntel application needs changes",
            f"Reason: {reason}",
            f"Sign in to correct and resubmit it: {settings.public_url}/login",
        )  # fmt: skip


def contact_requested(db: Session, settings: Settings, seller: User, buyer: User, grade: str) -> None:
    notices.add(db, seller, "contactRequested", "/app/contacts", f"{buyer.organisation.name}: {grade}")
    _queue(
        db, seller, "New contact request",
        f"{buyer.organisation.name} ({buyer.organisation.city}) asks for contact about your lot: {grade}.",
        "Contact details are shared with both sides only if you accept.",
        f"Answer the request: {settings.public_url}/app/contacts",
    )  # fmt: skip


def contact_answered(
    db: Session, settings: Settings, buyer: User, seller: User, grade: str, accepted: bool
) -> None:
    answer = "accepted" if accepted else "declined"
    kind = "contactAccepted" if accepted else "contactDeclined"
    notices.add(db, buyer, kind, "/app/contacts", f"{seller.organisation.name}: {grade}")
    _queue(
        db, buyer, f"Contact request {answer}",
        f"{seller.organisation.name} {answer} your contact request about: {grade}.",
        f"See your requests: {settings.public_url}/app/contacts",
    )  # fmt: skip


BOOKING_SUBJECTS = {
    "bookingPaid": "Inspection paid: assign an inspector",
    "bookingForLot": "Inspection booked for your lot",
    "bookingCancelled": "Inspection cancelled",
    "bookingMoved": "Inspection given to someone else",
    "bookingAssigned": "New inspection for you",
    "bookingAccepted": "Inspector confirmed",
    "bookingDeclined": "Inspector declined: assign someone else",
    "reportReady": "Inspection report is ready",
}


def booking_update(
    db: Session, settings: Settings, users: list[User], booking: Booking, kind: str, *lines: str
) -> None:
    """One message about a booking to each person."""
    for user in users:
        if user.deleted_at:
            continue
        link = f"/app/bookings/{booking.id}"
        notices.add(db, user, kind, link, f"{booking.lot['grade']}, {booking.visit_date:%d.%m.%Y}")
        _queue(
            db, user, BOOKING_SUBJECTS[kind],
            f"Inspection of {booking.lot['grade']} on {booking.visit_date:%d.%m.%Y}.",
            *lines,
            f"Details: {settings.public_url}{link}",
        )  # fmt: skip


def subscription_started(db: Session, settings: Settings, user: User, until: datetime) -> None:
    notices.add(db, user, "subscriptionStarted", "/app/intel", f"{until:%d.%m.%Y}")
    _queue(
        db, user, "Your market data subscription is active",
        f"You can use market data until {until:%d.%m.%Y}. Nothing is charged automatically after that.",
        f"Open market data: {settings.public_url}/app/intel",
    )  # fmt: skip


def lot_removed(db: Session, settings: Settings, seller: User, grade: str, reason: str) -> None:
    notices.add(db, seller, "lotRemoved", "/app/lots", grade)
    _queue(
        db, seller, "Your lot was removed",
        f"An administrator removed your lot: {grade}.",
        f"Reason: {reason}",
        f"Your lots: {settings.public_url}/app/lots",
    )  # fmt: skip


def status_changed(db: Session, settings: Settings, user: User, reason: str) -> None:
    if user.status == "suspended":
        _queue(
            db, user, "Your ScrapIntel account was suspended",
            f"Reason: {reason}",
            "You can't sign in and your lots are hidden until an administrator lifts the suspension.",
        )  # fmt: skip
    else:
        _queue(
            db, user, "Your ScrapIntel account is active again",
            f"You can sign in as before: {settings.public_url}/login",
        )  # fmt: skip


def deletion_requested(db: Session, settings: Settings, admins: list[User], user: User) -> None:
    for admin in admins:
        notices.add(db, admin, "deletionRequested", "/app/privacy", user.organisation.name)
        _queue(
            db, admin, "Account deletion requested",
            f"{user.organisation.name} asks for their account to be deleted.",
            f"Handle the request: {settings.public_url}/app/privacy",
        )  # fmt: skip


def deletion_rejected(db: Session, settings: Settings, user: User, reason: str) -> None:
    notices.add(db, user, "deletionRejected", "/app/settings")
    _queue(
        db, user, "Your account was not deleted",
        f"Reason: {reason}",
        f"You can ask again in your settings: {settings.public_url}/app/settings",
    )  # fmt: skip


def account_deleted(db: Session, settings: Settings, user: User) -> None:
    _queue(
        db, user, "Your ScrapIntel account was deleted",
        "Your personal details were removed. Finished inspections, their reports and payments are kept with "
        "your company name, because the other companies involved still need them.",
    )  # fmt: skip
