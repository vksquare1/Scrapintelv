from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Response
from sqlalchemy import func, select
from sqlalchemy.orm import joinedload

from .. import bookings, report_pdf
from ..accounts import audit
from ..deps import Admin, Config, Db, approved
from ..errors import AppError
from ..models import Booking, InspectorProfile, Metal, Payment, Report, User
from ..paging import PageNumber, paginate
from ..schemas import (
    AssignInput,
    BookingInput,
    BookingOut,
    BookingSummary,
    InspectorOut,
    InspectorSettings,
    JobAnswer,
    Page,
    PaymentInput,
    PaymentOut,
    ReportInput,
    ReportOut,
)
from .market import Buyer, visible_lot

router = APIRouter(prefix="/api", tags=["inspections"])
Participant = Annotated[User, Depends(approved("buyer", "seller", "inspector", "admin"))]
Inspector = Annotated[User, Depends(approved("inspector"))]
Payer = Annotated[User, Depends(approved("buyer", "admin"))]

# Statuses in which each role has the next move.
WAITING_FOR = {
    "buyer": bookings.UNPAID,
    "seller": (),
    "inspector": ("assigned", "accepted"),
    "admin": ("paid", "declined"),
}


def _summary(booking: Booking) -> dict:
    inspector = booking.inspector
    return dict(
        id=booking.id, status=booking.status, lot=booking.lot, site=booking.site,
        visit_date=booking.visit_date, created_at=booking.created_at,
        buyer=booking.buyer.organisation.name, seller=booking.seller.organisation.name,
        inspector=inspector.organisation.name if inspector else None,
    )  # fmt: skip


def _report(report: Report) -> ReportOut:
    return ReportOut(
        status=report.status, version=report.version, observed=report.observed,
        quantity_kg=report.quantity_kg, contamination=report.contamination, method=report.method,
        findings=report.findings, verdict=report.verdict, submitted_at=report.submitted_at,
        photo_ids=[link.photo_id for link in report.photos],
    )  # fmt: skip


def _out(user: User, booking: Booking) -> BookingOut:
    report = bookings.report_for(user, booking)
    return BookingOut(
        **_summary(booking), scope=booking.scope,
        fee_cents=booking.fee_cents if user.role in ("buyer", "admin") else None,
        decline_reason=booking.decline_reason if user.role in ("admin", "inspector") else None,
        actions=bookings.actions(user, booking), report=_report(report) if report else None,
    )  # fmt: skip


@router.get("/bookings")
def list_bookings(
    user: Participant,
    db: Db,
    status: Literal["all", "waiting", "open", "submitted", "cancelled"] = "all",
    page: PageNumber = 1,
) -> Page[BookingSummary]:
    query = select(Booking).where(bookings.visible_to(user))
    if status == "waiting":
        query = query.where(Booking.status.in_(WAITING_FOR[user.role]))
    elif status == "open":
        query = query.where(Booking.status.not_in(bookings.FINISHED))
    elif status != "all":
        query = query.where(Booking.status == status)
    people = (joinedload(Booking.buyer), joinedload(Booking.seller), joinedload(Booking.inspector))
    query = query.options(*people).order_by(Booking.created_at.desc(), Booking.id)
    return Page(**paginate(db, query, page, 12, _summary))


@router.post("/lots/{lot_id}/bookings", status_code=201)
def create(lot_id: str, data: BookingInput, buyer: Buyer, db: Db) -> BookingOut:
    return _out(buyer, bookings.create(db, buyer, visible_lot(db, lot_id), data))


@router.get("/bookings/{booking_id}")
def get(booking_id: str, user: Participant, db: Db) -> BookingOut:
    return _out(user, bookings.find(db, user, booking_id))


@router.post("/bookings/{booking_id}/payment")
def pay(booking_id: str, data: PaymentInput, buyer: Buyer, db: Db, settings: Config) -> BookingOut:
    return _out(buyer, bookings.pay(db, settings, buyer, booking_id, data.outcome == "success"))


@router.post("/bookings/{booking_id}/cancel")
def cancel(booking_id: str, user: Payer, db: Db, settings: Config) -> BookingOut:
    return _out(user, bookings.cancel(db, settings, user, booking_id))


@router.get("/bookings/{booking_id}/inspectors")
def candidates(booking_id: str, admin: Admin, db: Db) -> list[InspectorOut]:
    booking = bookings.find(db, admin, booking_id)
    return [_inspector(db, user) for user in bookings.candidates(db, booking)]


@router.post("/bookings/{booking_id}/assign")
def assign(booking_id: str, data: AssignInput, admin: Admin, db: Db, settings: Config) -> BookingOut:
    return _out(admin, bookings.assign(db, settings, admin, booking_id, data.inspector_id))


@router.post("/bookings/{booking_id}/answer")
def answer(booking_id: str, data: JobAnswer, inspector: Inspector, db: Db, settings: Config) -> BookingOut:
    booking = bookings.answer(db, settings, inspector, booking_id, data.status, data.reason)
    return _out(inspector, booking)


@router.put("/bookings/{booking_id}/report")
def save_report(
    booking_id: str, data: ReportInput, inspector: Inspector, db: Db, settings: Config
) -> BookingOut:
    return _out(inspector, bookings.save_report(db, settings, inspector, booking_id, data, submit=False))


@router.post("/bookings/{booking_id}/report/submit")
def submit_report(
    booking_id: str, data: ReportInput, inspector: Inspector, db: Db, settings: Config
) -> BookingOut:
    return _out(inspector, bookings.save_report(db, settings, inspector, booking_id, data, submit=True))


@router.get("/bookings/{booking_id}/report.pdf")
def download_report(booking_id: str, user: Participant, db: Db, settings: Config) -> Response:
    booking = bookings.find(db, user, booking_id)
    if booking.status != "submitted":
        raise AppError(404, "notFound")
    name = f"inspection-{booking.visit_date:%Y-%m-%d}-{booking.id[:8]}.pdf"
    return Response(
        report_pdf.build(settings, booking),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


@router.get("/payments")
def list_payments(user: Payer, db: Db, page: PageNumber = 1) -> Page[PaymentOut]:
    query = select(Payment).options(joinedload(Payment.user))
    if user.role != "admin":
        query = query.where(Payment.user_id == user.id)

    def convert(payment: Payment) -> PaymentOut:
        return PaymentOut(
            id=payment.id, booking_id=payment.booking_id, kind=payment.kind,
            company=payment.user.organisation.name, amount_cents=payment.amount_cents,
            currency=payment.currency, status=payment.status, created_at=payment.created_at,
            refunded_at=payment.refunded_at,
        )  # fmt: skip

    return Page(**paginate(db, query.order_by(Payment.created_at.desc(), Payment.id), page, 20, convert))


def _inspector(db: Db, user: User) -> InspectorOut:
    profile = bookings.inspector_profile(db, user)
    return InspectorOut(
        id=user.id, name=user.name, city=user.organisation.city, available=profile.available,
        metals=profile.metals, open_jobs=bookings.open_jobs(db, user),
    )  # fmt: skip


@router.get("/admin/inspectors")
def network(admin: Admin, db: Db) -> list[InspectorOut]:
    return sorted((_inspector(db, user) for user in bookings.inspectors(db)), key=lambda i: i.name.casefold())


@router.get("/inspector/settings")
def get_settings(inspector: Inspector, db: Db) -> InspectorSettings:
    profile = bookings.inspector_profile(db, inspector)
    return InspectorSettings(available=profile.available, metals=profile.metals)


@router.put("/inspector/settings")
def set_settings(data: InspectorSettings, inspector: Inspector, db: Db) -> InspectorSettings:
    metals = list(dict.fromkeys(data.metals))
    if db.scalar(select(func.count()).where(Metal.code.in_(metals))) != len(metals):
        raise AppError(422, "checkFields", {"metals": "invalidValue"})
    db.merge(InspectorProfile(user_id=inspector.id, available=data.available, metals=metals))
    audit(db, inspector, "inspector.settings_changed", inspector.id, available=data.available)
    db.commit()
    return InspectorSettings(available=data.available, metals=metals)
