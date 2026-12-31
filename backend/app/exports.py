"""Tables as CSV or Excel. Everyone exports exactly the records they can see on screen."""

import csv
from datetime import date, datetime
from io import BytesIO, StringIO

import xlsxwriter
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from . import bookings
from .models import AuditEntry, Booking, ContactRequest, Lot, Payment, User

Table = tuple[list[str], list[list]]


def lots(db: Session, user: User) -> Table:
    query = select(Lot).join(Lot.seller).options(joinedload(Lot.seller)).order_by(Lot.created_at.desc())
    if user.role == "seller":
        query = query.where(Lot.seller_id == user.id)
    elif user.role == "buyer":
        query = query.where(Lot.status == "published", User.status == "active")
    else:  # Nobody but the seller has seen a draft.
        query = query.where(Lot.status != "draft")
    head = ["Lot", "Company", "Metal", "HS code", "Grade", "Tonnes", "Asking price EUR per tonne", "City",
            "Specification", "Status", "Published (UTC)"]  # fmt: skip
    return head, [
        [lot.id, lot.seller.organisation.name, lot.material.name_en, lot.hs, lot.grade,
            lot.quantity_kg / 1000,
         lot.price_cents / 100, lot.city, lot.spec, lot.status, lot.published_at]
        for lot in db.scalars(query).unique()
    ]  # fmt: skip


def contacts(db: Session, user: User) -> Table:
    mine = ContactRequest.buyer_id if user.role == "buyer" else ContactRequest.seller_id
    query = select(ContactRequest).where(mine == user.id).order_by(ContactRequest.created_at.desc())
    rows = []
    for contact in db.scalars(query).unique():
        other = contact.seller if user.role == "buyer" else contact.buyer
        shown = contact.status == "accepted" and not other.deleted_at
        person = [other.name, other.email, other.phone] if shown else ["", "", ""]
        rows.append([contact.created_at, contact.status, contact.lot.material.name_en, contact.lot.grade,
                     other.organisation.name, other.organisation.city, *person])  # fmt: skip
    return ["Requested (UTC)", "Status", "Metal", "Grade", "Company", "City", "Name", "Email", "Phone"], rows


def inspections(db: Session, user: User) -> Table:
    query = select(Booking).where(bookings.visible_to(user)).order_by(Booking.created_at.desc())
    head = ["Inspection", "Visit date", "Status", "Metal", "Grade", "Buyer", "Seller", "Inspector", "Site",
            "Result", "Report submitted (UTC)"]  # fmt: skip
    rows = []
    for item in db.scalars(query).unique():
        report = item.report if item.status == "submitted" else None
        rows.append([
            item.id, item.visit_date, item.status, item.lot.get("metal_name", item.lot["metal"]),
            item.lot["grade"],
            item.buyer.organisation.name, item.seller.organisation.name,
            item.inspector.organisation.name if item.inspector else "", item.site,
            report.verdict if report else "", report.submitted_at if report else None,
        ])  # fmt: skip
    return head, rows


def payments(db: Session, user: User) -> Table:
    query = select(Payment).options(joinedload(Payment.user)).order_by(Payment.created_at.desc())
    if user.role != "admin":
        query = query.where(Payment.user_id == user.id)
    head = ["Payment", "Date (UTC)", "Company", "Type", "Amount", "Currency", "Status", "Refunded (UTC)",
            "Inspection"]  # fmt: skip
    return head, [
        [p.id, p.created_at, p.user.organisation.name, p.kind, p.amount_cents / 100, p.currency, p.status,
         p.refunded_at, p.booking_id]
        for p in db.scalars(query).unique()
    ]  # fmt: skip


def users(db: Session, _user: User) -> Table:
    query = select(User).where(User.deleted_at.is_(None)).order_by(User.created_at.desc())
    head = ["User", "Role", "Company", "City", "Country", "Name", "Email", "Phone", "Application", "Status",
            "Registered (UTC)", "Last sign-in (UTC)"]  # fmt: skip
    return head, [
        [u.id, u.role, u.organisation.name, u.organisation.city, u.organisation.country, u.name, u.email,
         u.phone, u.approval, u.state, u.created_at, u.last_login_at]
        for u in db.scalars(query).unique()
    ]  # fmt: skip


def activity(db: Session, _user: User) -> Table:
    query = select(AuditEntry, User).outerjoin(User, User.id == AuditEntry.actor_id)
    query = query.order_by(AuditEntry.id.desc())
    return ["Time (UTC)", "Person", "Email", "Action", "Record", "Details"], [
        [e.created_at, u.name if u else "", u.email if u else "", e.action, e.target_id,
         "; ".join(f"{k}: {v}" for k, v in (e.data or {}).items())]
        for e, u in db.execute(query).unique()
    ]  # fmt: skip


# Name in the address: [who may download it, how to build it]
TABLES = {
    "lots": (("buyer", "seller", "admin"), lots),
    "contacts": (("buyer", "seller"), contacts),
    "inspections": (("buyer", "seller", "inspector", "admin"), inspections),
    "payments": (("buyer", "admin"), payments),
    "users": (("admin",), users),
    "audit": (("admin",), activity),
}


def _plain(value):
    if isinstance(value, datetime):
        return f"{value:%Y-%m-%d %H:%M}"
    if isinstance(value, date):
        return value.isoformat()
    return "" if value is None else value


def _csv_cell(value):
    value = _plain(value)
    # A spreadsheet would run text such as "=HYPERLINK(...)" typed in by someone else.
    risky = isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r"))
    return f"'{value}" if risky else value


def as_csv(table: Table) -> bytes:
    head, rows = table
    text = StringIO(newline="")
    csv.writer(text).writerows([head, *([_csv_cell(cell) for cell in row] for row in rows)])
    return text.getvalue().encode("utf-8-sig")  # The mark tells Excel that this is UTF-8.


def as_xlsx(table: Table) -> bytes:
    head, rows = table
    result = BytesIO()
    # Text stays text, so a cell can't become a formula or a link.
    options = {"in_memory": True, "strings_to_formulas": False, "strings_to_urls": False}
    with xlsxwriter.Workbook(result, options) as book:
        sheet = book.add_worksheet("ScrapIntel")
        sheet.write_row(0, 0, head, book.add_format({"bold": True}))
        for number, row in enumerate(rows, 1):
            sheet.write_row(number, 0, [_plain(cell) for cell in row])
        sheet.freeze_panes(1, 0)
        sheet.autofilter(0, 0, len(rows), len(head) - 1)
        sheet.set_column(0, len(head) - 1, 20)
    return result.getvalue()
