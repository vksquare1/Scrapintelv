"""A person's own data: a copy of it, and erasing it.

Erasing removes the person but keeps what the other side of a deal still needs: finished inspections, their
reports and payments, with the company name and city. How long those must stay needs a legal decision.
"""

import json
import zipfile
from datetime import date, datetime
from io import BytesIO

from sqlalchemy import delete, inspect, select, update
from sqlalchemy.orm import Session

from . import bookings, listings, mailer, photos
from .accounts import active_admins, audit
from .config import Settings
from .db import now
from .errors import AppError
from .models import (
    AuditEntry,
    Booking,
    ContactRequest,
    EmailToken,
    InspectorProfile,
    Lot,
    LotRevision,
    Notice,
    OutboxEmail,
    Payment,
    Photo,
    PrivacyRequest,
    Report,
    SavedLot,
    Subscription,
    User,
    UserSession,
)
from .security import password_ok_for

SECRET = {"password_hash", "search_text"}


def _row(record) -> dict:
    names = [c.key for c in inspect(type(record)).column_attrs]
    return {name: getattr(record, name) for name in names if name not in SECRET}


def _text(value) -> str:
    if isinstance(value, datetime | date):
        return value.isoformat()
    raise TypeError(type(value))


def copy_of_data(db: Session, settings: Settings, user: User) -> bytes:
    """A ZIP with everything stored about this person. Other people appear only as record numbers."""

    def rows(model, *conditions) -> list[dict]:
        return [_row(record) for record in db.scalars(select(model).where(*conditions)).unique()]

    own_lots = select(Lot.id).where(Lot.seller_id == user.id)
    own_jobs = select(Booking.id).where(Booking.inspector_id == user.id)
    data = {
        "exported_at": now(),
        "account": _row(user),
        "company": _row(user.organisation),
        "application": _row(user.application) if user.application else None,
        "lots": rows(Lot, Lot.seller_id == user.id),
        "lot_versions": rows(LotRevision, LotRevision.lot_id.in_(own_lots)),
        "saved_lots": rows(SavedLot, SavedLot.user_id == user.id),
        "contact_requests": rows(
            ContactRequest, (ContactRequest.buyer_id == user.id) | (ContactRequest.seller_id == user.id)
        ),
        # The reason for declining is between inspector and administrator, the fee between buyer and platform.
        "inspections": [
            {
                k: v for k, v in row.items()
                if (k != "decline_reason" or row["inspector_id"] == user.id)
                and (k != "fee_cents" or row["buyer_id"] == user.id)
            }
            for row in rows(Booking, bookings.visible_to(user))
        ] if user.role != "admin" else [],
        "reports": rows(Report, Report.booking_id.in_(own_jobs)),
        "inspector_settings": rows(InspectorProfile, InspectorProfile.user_id == user.id),
        "payments": rows(Payment, Payment.user_id == user.id),
        "subscription": rows(Subscription, Subscription.user_id == user.id),
        "notifications": rows(Notice, Notice.user_id == user.id),
        "privacy_requests": rows(PrivacyRequest, PrivacyRequest.user_id == user.id),
        "activity": rows(AuditEntry, AuditEntry.actor_id == user.id),
        "photos": rows(Photo, Photo.owner_id == user.id),
    }  # fmt: skip
    result = BytesIO()
    with zipfile.ZipFile(result, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("data.json", json.dumps(data, default=_text, ensure_ascii=False, indent=2))
        for photo in data["photos"]:
            content = photos.read(db, settings, photo["id"])
            if content is not None:
                archive.writestr(f"photos/{photo['id']}.jpg", content, compress_type=zipfile.ZIP_STORED)
    return result.getvalue()


# --- Deleting an account ----------------------------------------------------------------------------


def pending(db: Session, user: User) -> PrivacyRequest | None:
    return db.scalar(
        select(PrivacyRequest).where(PrivacyRequest.user_id == user.id, PrivacyRequest.status == "pending")
    )


def _refuse_while_busy(db: Session, user: User) -> None:
    query = select(Booking.id).where(bookings.visible_to(user), Booking.status.not_in(bookings.FINISHED))
    if db.scalar(query.limit(1)):
        raise AppError(409, "openBookingsRemain")


def request_deletion(db: Session, settings: Settings, user: User, password: str) -> PrivacyRequest:
    user_id = user.id
    password_ok_for(db, user, password)
    user = db.get(User, user_id, populate_existing=True)
    if user.role == "admin":  # Otherwise the last administrator could disappear.
        raise AppError(403, "forbidden")
    existing = pending(db, user)
    if existing:
        return existing
    _refuse_while_busy(db, user)
    request = PrivacyRequest(user_id=user.id)
    db.add(request)
    db.flush()
    mailer.deletion_requested(db, settings, active_admins(db), user)
    audit(db, user, "privacy.deletion_requested", request.id)
    db.commit()
    return request


def withdraw(db: Session, user: User) -> None:
    request = pending(db, user)
    if not request:
        raise AppError(409, "stateConflict")
    request.status, request.handled_at = "withdrawn", now()
    audit(db, user, "privacy.deletion_withdrawn", request.id)
    db.commit()


def decide(
    db: Session, settings: Settings, admin: User, request_id: str, status: str, reason: str
) -> PrivacyRequest:
    request = db.get(PrivacyRequest, request_id)
    if not request:
        raise AppError(404, "notFound")
    if request.status != "pending":
        raise AppError(409, "stateConflict")
    if status == "rejected" and not reason:
        raise AppError(422, "checkFields", {"reason": "required"})
    request.status, request.reason = status, reason or None
    request.handled_at, request.handled_by = now(), admin.id
    unused = []
    if status == "completed":
        _refuse_while_busy(db, request.user)
        unused = _erase(db, settings, admin, request.user)
    else:
        mailer.deletion_rejected(db, settings, request.user, reason)
    audit(db, admin, f"privacy.deletion_{status}", request.id)
    db.commit()
    for photo_id in unused:
        photos.path_of(settings, photo_id).unlink(missing_ok=True)
    return request


def _erase(db: Session, settings: Settings, admin: User, user: User) -> list[str]:
    """Returns the photos whose files can go once this is committed."""
    took_part = db.scalar(select(Booking.id).where(bookings.visible_to(user)).limit(1))
    for lot in db.scalars(select(Lot).where(Lot.seller_id == user.id, Lot.status != "withdrawn")).all():
        listings.close(db, lot, admin, "withdrawn")
    waiting = (ContactRequest.buyer_id == user.id) | (ContactRequest.seller_id == user.id)
    db.execute(
        update(ContactRequest)
        .where(waiting, ContactRequest.status == "requested")
        .values(status="declined", responded_at=now())
    )
    for model in (UserSession, EmailToken, SavedLot, Notice, Subscription, InspectorProfile):
        db.execute(delete(model).where(model.user_id == user.id))
    unused = list(db.scalars(select(Photo.id).where(Photo.owner_id == user.id, Photo.attached.is_(False))))
    db.execute(delete(Photo).where(Photo.id.in_(unused)))
    db.execute(delete(OutboxEmail).where(OutboxEmail.recipient == user.email))
    mailer.account_deleted(db, settings, user)

    user.name, user.phone, user.email = "Deleted account", "", f"deleted-{user.id}@invalid"
    user.password_hash, user.status, user.deleted_at = "", "suspended", now()
    company = user.organisation
    company.registration = ""
    if not took_part:
        company.name, company.city = "Deleted company", ""
        db.execute(update(Lot).where(Lot.seller_id == user.id).values(search_text=""))
    if user.application:
        user.application.details, user.application.reason = "", None
    return unused
