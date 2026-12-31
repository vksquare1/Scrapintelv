"""Inspection rules.

paymentPending / paymentFailed -> paid -> assigned -> accepted -> submitted
An inspector can decline, or be suspended, which lets the administrator assign someone else. Buyers can
cancel until an inspector has accepted; administrators can cancel until the report is submitted. Cancelling
refunds.
"""

from datetime import date, timedelta
from datetime import datetime as clock
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import mailer, payments
from .accounts import active_admins, audit
from .config import Settings
from .db import now
from .errors import AppError
from .listings import CONTENT
from .models import (
    Booking,
    ContactRequest,
    InspectorProfile,
    Lot,
    Metal,
    Photo,
    PlatformSettings,
    Report,
    ReportPhoto,
    User,
)
from .schemas import BookingInput, ReportInput

FURTHEST_DAYS = 365
UNPAID = ("paymentPending", "paymentFailed")
ASSIGNABLE = ("paid", "declined", "assigned")
FINISHED = ("submitted", "cancelled")
REQUIRED_IN_REPORT = ("observed", "contamination", "method", "findings")


def today() -> date:
    """Visits happen in Germany, so "today" is the German date."""
    return clock.now(ZoneInfo("Europe/Berlin")).date()


def _abandoned(booking: Booking) -> bool:
    """The inspector accepted, but the account was suspended since."""
    return booking.status == "accepted" and booking.inspector.status != "active"


def actions(user: User, booking: Booking) -> list[str]:
    """What this person can do next. The interface shows exactly these, and every change checks them."""
    status, allowed = booking.status, []
    if user.id == booking.buyer_id:
        if status in UNPAID:
            allowed.append("pay")
        if status in (*UNPAID, *ASSIGNABLE):
            allowed.append("cancel")
    if user.role == "admin":
        if status in ASSIGNABLE or _abandoned(booking):
            allowed.append("assign")
        if status not in FINISHED:
            allowed.append("cancel")
    if user.id == booking.inspector_id:
        if status == "assigned":
            allowed.append("answer")
        if status == "accepted":
            allowed.append("report")
    return allowed


def visible_to(user: User):
    """Filter for the bookings this person takes part in."""
    if user.role == "admin":
        return Booking.id.is_not(None)
    column = {"buyer": Booking.buyer_id, "seller": Booking.seller_id, "inspector": Booking.inspector_id}
    return column[user.role] == user.id


def find(db: Session, user: User, booking_id: str) -> Booking:
    booking = db.scalar(select(Booking).where(Booking.id == booking_id, visible_to(user)))
    if not booking:
        raise AppError(404, "notFound")
    return booking


def _find_for(db: Session, user: User, booking_id: str, action: str) -> Booking:
    booking = find(db, user, booking_id)
    if action not in actions(user, booking):
        raise AppError(409, "stateConflict")
    return booking


def _not_past(booking: Booking) -> None:
    if booking.visit_date < today():
        raise AppError(409, "visitDatePassed")


# --- Buyer ------------------------------------------------------------------------------------------


def create(db: Session, buyer: User, lot: Lot, data: BookingInput) -> Booking:
    accepted = select(ContactRequest.id).where(
        ContactRequest.lot_id == lot.id,
        ContactRequest.buyer_id == buyer.id,
        ContactRequest.status == "accepted",
    )
    if not db.scalar(accepted):
        raise AppError(409, "contactRequired")
    if not today() <= data.visit_date <= today() + timedelta(days=FURTHEST_DAYS):
        raise AppError(422, "checkFields", {"visit_date": "invalidVisitDate"})
    unpaid = select(Booking.id).where(
        Booking.lot_id == lot.id, Booking.buyer_id == buyer.id, Booking.status.in_(UNPAID)
    )
    if db.scalar(unpaid):  # Also stops a double click from booking twice.
        raise AppError(409, "bookingUnpaid")
    snapshot = {name: getattr(lot, name) for name in CONTENT} | {
        "hs": lot.hs, "metal_name": lot.material.name_en, "version": lot.version
    }  # fmt: skip
    booking = Booking(
        lot_id=lot.id, buyer=buyer, seller=lot.seller, lot=snapshot, photo_id=lot.photo_id, site=data.site,
        visit_date=data.visit_date, scope=data.scope,
        fee_cents=db.get(PlatformSettings, 1).inspection_fee_cents, status="paymentPending",
    )  # fmt: skip
    db.add(booking)
    db.flush()
    audit(db, buyer, "booking.created", booking.id)
    db.commit()
    return booking


def pay(db: Session, settings: Settings, buyer: User, booking_id: str, succeeded: bool) -> Booking:
    booking = find(db, buyer, booking_id)
    if payments.for_booking(db, booking):  # A repeated request must not charge twice.
        return booking
    if "pay" not in actions(buyer, booking):
        raise AppError(409, "stateConflict")
    _not_past(booking)
    payments.record(db, buyer, "inspection", booking.fee_cents, succeeded, booking)
    booking.status = "paid" if succeeded else "paymentFailed"
    if succeeded:
        mailer.booking_update(
            db,
            settings,
            active_admins(db),
            booking,
            "bookingPaid",
            f"Site: {booking.site}",
        )
        mailer.booking_update(
            db, settings, [booking.seller], booking, "bookingForLot",
            f"{buyer.organisation.name} booked an independent inspection at: {booking.site}",
        )  # fmt: skip
    audit(db, buyer, "booking.paid" if succeeded else "booking.payment_failed", booking.id)
    db.commit()
    return booking


def cancel(db: Session, settings: Settings, user: User, booking_id: str) -> Booking:
    booking = _find_for(db, user, booking_id, "cancel")
    informed = [booking.buyer]
    if booking.status not in UNPAID:  # Until payment nobody else has heard of the booking.
        informed.append(booking.seller)
    if booking.status in ("assigned", "accepted"):
        informed.append(booking.inspector)
    refunded = payments.refund(db, booking)
    booking.status = "cancelled"
    lines = ["The fee is refunded to the buyer."] if refunded else []
    mailer.booking_update(db, settings, informed, booking, "bookingCancelled", *lines)
    audit(db, user, "booking.cancelled", booking.id, refunded=refunded)
    db.commit()
    return booking


# --- Assignment -------------------------------------------------------------------------------------


def inspector_profile(db: Session, inspector: User) -> InspectorProfile:
    """Inspectors start out available for every metal until they say otherwise."""
    return db.get(InspectorProfile, inspector.id) or InspectorProfile(
        user_id=inspector.id,
        available=True,
        metals=list(db.scalars(select(Metal.code).order_by(Metal.position))),
    )


def inspectors(db: Session) -> list[User]:
    query = select(User).where(User.role == "inspector", User.status == "active")
    return [user for user in db.scalars(query).unique() if user.approval == "approved"]


def open_jobs(db: Session, inspector: User) -> int:
    query = select(func.count()).where(
        Booking.inspector_id == inspector.id, Booking.status.in_(["assigned", "accepted"])
    )
    return db.scalar(query)


def candidates(db: Session, booking: Booking) -> list[User]:
    """Inspectors who can take this visit, those in the lot's city first."""
    busy = set(
        db.scalars(
            select(Booking.inspector_id).where(
                Booking.visit_date == booking.visit_date, Booking.status.in_(["assigned", "accepted"])
            )
        )
    )
    found = []
    for user in inspectors(db):
        profile = inspector_profile(db, user)
        if user.id not in busy and profile.available and booking.lot["metal"] in profile.metals:
            found.append(user)
    city = booking.lot["city"].casefold()
    return sorted(found, key=lambda u: (u.organisation.city.casefold() != city, u.name.casefold()))


def assign(db: Session, settings: Settings, admin: User, booking_id: str, inspector_id: str) -> Booking:
    booking = _find_for(db, admin, booking_id, "assign")
    _not_past(booking)
    inspector = next((user for user in candidates(db, booking) if user.id == inspector_id), None)
    if not inspector:
        raise AppError(409, "inspectorUnavailable")
    if booking.report:  # An unfinished draft belongs to the previous inspector.
        db.delete(booking.report)
        db.flush()
        db.expire(booking, ["report"])
    if booking.status == "assigned":  # Replacing someone who hasn't answered.
        mailer.booking_update(
            db,
            settings,
            [booking.inspector],
            booking,
            "bookingMoved",
            "No action is needed.",
        )
    booking.inspector, booking.status, booking.decline_reason = inspector, "assigned", None
    mailer.booking_update(
        db, settings, [inspector], booking, "bookingAssigned", f"Site: {booking.site}",
        "Please accept or decline.",
    )  # fmt: skip
    audit(db, admin, "booking.assigned", booking.id, inspector=inspector.id)
    db.commit()
    return booking


def answer(
    db: Session, settings: Settings, inspector: User, booking_id: str, status: str, reason: str
) -> Booking:
    booking = _find_for(db, inspector, booking_id, "answer")
    if status == "accepted":
        _not_past(booking)
        mailer.booking_update(
            db, settings, [booking.buyer, booking.seller], booking, "bookingAccepted",
            f"{inspector.organisation.name} will carry out the inspection.",
        )  # fmt: skip
    else:
        if not reason:
            raise AppError(422, "checkFields", {"reason": "required"})
        mailer.booking_update(
            db, settings, active_admins(db), booking, "bookingDeclined", f"Reason: {reason}"
        )
    booking.status, booking.decline_reason = status, reason if status == "declined" else None
    audit(db, inspector, f"booking.{status}", booking.id)
    db.commit()
    return booking


# --- Report -----------------------------------------------------------------------------------------


def save_report(
    db: Session, settings: Settings, inspector: User, booking_id: str, data: ReportInput, submit: bool
) -> Booking:
    booking = _find_for(db, inspector, booking_id, "report")
    report = booking.report
    if data.version != (report.version if report else 0):
        raise AppError(409, "versionConflict")
    if submit:
        _check_complete(booking, data)
    if report:
        report.version += 1
    else:
        report = Report(booking=booking, version=1, status="draft")
        db.add(report)
    for name in (*REQUIRED_IN_REPORT, "quantity_kg", "verdict"):
        setattr(report, name, getattr(data, name))
    report.updated_at = now()
    _set_photos(db, inspector, report, data.photo_ids)
    if submit:
        report.status, report.submitted_at, booking.status = "submitted", now(), "submitted"
        people = [booking.buyer, booking.seller, *active_admins(db)]
        mailer.booking_update(db, settings, people, booking, "reportReady")
        audit(db, inspector, "report.submitted", booking.id, verdict=report.verdict)
    db.commit()
    return booking


def _check_complete(booking: Booking, data: ReportInput) -> None:
    if booking.visit_date > today():
        raise AppError(409, "visitNotYet")
    missing = {name: "required" for name in REQUIRED_IN_REPORT if not getattr(data, name)}
    missing |= {name: "required" for name in ("quantity_kg", "verdict") if getattr(data, name) is None}
    if not data.photo_ids:
        missing["photo_ids"] = "photoRequired"
    if missing:
        raise AppError(422, "checkFields", missing)


def _set_photos(db: Session, inspector: User, report: Report, photo_ids: list[str]) -> None:
    unique = list(dict.fromkeys(photo_ids))
    if [link.photo_id for link in report.photos] == unique:
        return
    report.photos.clear()
    db.flush()  # Remove the old positions before reusing them.
    for position, photo_id in enumerate(unique):
        photo = db.get(Photo, photo_id)
        if not photo or photo.owner_id != inspector.id:
            raise AppError(422, "checkFields", {"photo_ids": "invalidPhoto"})
        photo.attached = True
        report.photos.append(ReportPhoto(position=position, photo_id=photo_id))


def report_for(user: User, booking: Booking) -> Report | None:
    """Drafts are private to the inspector and administrators."""
    report = booking.report
    if report and (report.status == "submitted" or user.role == "admin" or user.id == booking.inspector_id):
        return report
    return None
