"""What buyers see: search, shortlist and asking for contact."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import Select, delete, select
from sqlalchemy.orm import Session, joinedload

from .. import mailer
from ..accounts import audit
from ..deps import Config, Db, approved
from ..errors import AppError
from ..models import ContactRequest, Lot, SavedLot, User
from ..paging import PageNumber, SearchText, lot_search, paginate
from ..schemas import LotBase, MarketLotOut, Ok, Page

router = APIRouter(prefix="/api", tags=["marketplace"])
Buyer = Annotated[User, Depends(approved("buyer"))]
Trader = Annotated[User, Depends(approved("buyer", "seller"))]
MetalFilter = Annotated[str, Query(max_length=20)]  # A code, or "all"
Sort = Literal["newest", "low", "high"]
SORTS = {
    "newest": Lot.published_at.desc(),
    "low": Lot.price_cents.asc(),
    "high": Lot.price_cents.desc(),
}


def visible_lots() -> Select:
    """Published by an account that is still active."""
    return select(Lot).join(Lot.seller).where(Lot.status == "published", User.status == "active")


def visible_lot(db: Session, lot_id: str) -> Lot:
    lot = db.scalar(visible_lots().where(Lot.id == lot_id))
    if not lot:
        raise AppError(404, "notFound")
    return lot


@router.get("/lots")
def search(
    buyer: Buyer,
    db: Db,
    q: SearchText = "",
    metal: MetalFilter = "all",
    sort: Sort = "newest",
    saved: bool = False,
    page: PageNumber = 1,
) -> Page[MarketLotOut]:
    contact = (
        select(ContactRequest.status)
        .where(ContactRequest.lot_id == Lot.id, ContactRequest.buyer_id == buyer.id)
        .order_by(ContactRequest.created_at.desc())
        .limit(1)
        .scalar_subquery()
    )
    query = (
        visible_lots()
        .options(joinedload(Lot.seller))
        .outerjoin(SavedLot, (SavedLot.lot_id == Lot.id) & (SavedLot.user_id == buyer.id))
        .add_columns(SavedLot.lot_id.is_not(None).label("is_saved"), contact.label("contact_status"))
        .where(lot_search(q))
    )
    if metal != "all":
        query = query.where(Lot.metal == metal)
    if saved:
        query = query.where(SavedLot.lot_id.is_not(None))

    def convert(lot: Lot, is_saved: bool, contact_status: str | None) -> MarketLotOut:
        return MarketLotOut(
            **LotBase.model_validate(lot).model_dump(), company=lot.seller.organisation.name,
            published_at=lot.published_at, saved=is_saved, contact=contact_status,
        )  # fmt: skip

    return Page(**paginate(db, query.order_by(SORTS[sort], Lot.id), page, 12, convert))


@router.put("/lots/{lot_id}/saved")
def save(lot_id: str, buyer: Buyer, db: Db) -> Ok:
    visible_lot(db, lot_id)
    if not db.get(SavedLot, (buyer.id, lot_id)):
        db.add(SavedLot(user_id=buyer.id, lot_id=lot_id))
        db.commit()
    return Ok()


@router.delete("/lots/{lot_id}/saved")
def unsave(lot_id: str, buyer: Buyer, db: Db) -> Ok:
    db.execute(delete(SavedLot).where(SavedLot.user_id == buyer.id, SavedLot.lot_id == lot_id))
    db.commit()
    return Ok()


@router.post("/lots/{lot_id}/contact", status_code=201)
def request_contact(lot_id: str, request: Request, buyer: Buyer, db: Db, settings: Config) -> Ok:
    if settings.rate_limits:
        request.app.state.limiter.check(f"contact|{buyer.id}", 30, 3600)
    lot = visible_lot(db, lot_id)
    still_open = select(ContactRequest.id).where(
        ContactRequest.lot_id == lot.id,
        ContactRequest.buyer_id == buyer.id,
        ContactRequest.status.in_(["requested", "accepted"]),
    )
    if db.scalar(still_open):
        raise AppError(409, "duplicate")
    contact = ContactRequest(lot_id=lot.id, buyer_id=buyer.id, seller_id=lot.seller_id)
    db.add(contact)
    db.flush()
    mailer.contact_requested(db, settings, lot.seller, buyer, lot.grade)
    audit(db, buyer, "contact.requested", contact.id)
    db.commit()
    return Ok()


@router.get("/lots/{lot_id}")
def lot(lot_id: str, buyer: Buyer, db: Db) -> LotBase:
    return LotBase.model_validate(visible_lot(db, lot_id))
