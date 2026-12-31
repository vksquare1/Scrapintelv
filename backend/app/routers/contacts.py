from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from .. import mailer
from ..accounts import audit
from ..db import now
from ..deps import Config, Db, approved
from ..errors import AppError
from ..models import ContactRequest, User
from ..paging import PageNumber, paginate
from ..schemas import ContactAnswer, ContactOut, LotBase, Page, PersonOut
from .market import Trader

router = APIRouter(prefix="/api/contacts", tags=["contacts"])


def _out(contact: ContactRequest, viewer: User) -> ContactOut:
    """Shows the other side. Personal details appear only once the seller has accepted."""
    other = contact.seller if viewer.id == contact.buyer_id else contact.buyer
    person = PersonOut(name=other.name, email=other.email, phone=other.phone)
    return ContactOut(
        id=contact.id, status=contact.status, created_at=contact.created_at,
        responded_at=contact.responded_at, lot=LotBase.model_validate(contact.lot),
        company=other.organisation.name, city=other.organisation.city, country=other.organisation.country,
        person=person if contact.status == "accepted" and not other.deleted_at else None,
    )  # fmt: skip


@router.get("")
def contacts(
    user: Trader,
    db: Db,
    status: Literal["all", "requested", "accepted", "declined"] = "all",
    page: PageNumber = 1,
) -> Page[ContactOut]:
    mine = ContactRequest.buyer_id if user.role == "buyer" else ContactRequest.seller_id
    query = select(ContactRequest).where(mine == user.id)
    if status != "all":
        query = query.where(ContactRequest.status == status)
    query = query.options(
        joinedload(ContactRequest.lot), joinedload(ContactRequest.buyer), joinedload(ContactRequest.seller)
    ).order_by(ContactRequest.created_at.desc(), ContactRequest.id)
    return Page(**paginate(db, query, page, 12, lambda c: _out(c, user)))


@router.post("/{contact_id}/answer")
def answer(
    contact_id: str,
    data: ContactAnswer,
    seller: Annotated[User, Depends(approved("seller"))],
    db: Db,
    settings: Config,
) -> ContactOut:
    contact = db.get(ContactRequest, contact_id)
    if not contact or contact.seller_id != seller.id:
        raise AppError(404, "notFound")
    if contact.status != "requested":
        raise AppError(409, "stateConflict")
    contact.status, contact.responded_at = data.status, now()
    accepted = data.status == "accepted"
    mailer.contact_answered(db, settings, contact.buyer, seller, contact.lot.grade, accepted)
    audit(db, seller, f"contact.{data.status}", contact.id)
    db.commit()
    return _out(contact, seller)
