"""Explicit, revocable public projections. Fixtures never appear publicly."""

from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pydantic import Field
from sqlalchemy import func, or_, select

from .. import photos
from ..accounts import audit
from ..db import now
from ..deps import Config, Db, approved
from ..errors import AppError
from ..listings import owned
from ..models import Application, Lot, Metal, Organisation, PublicLot, Requirement, User
from ..paging import PageNumber, SearchText, lot_search, paginate
from ..schemas import Input, Ok, line
from .market import SORTS, MetalFilter, Sort

router = APIRouter(prefix="/api", tags=["discovery"])
Buyer = Annotated[User, Depends(approved("buyer"))]
Seller = Annotated[User, Depends(approved("seller"))]
Trader = Annotated[User, Depends(approved("buyer", "seller"))]
METALS = {"Copper", "Aluminium", "Zinc"}


def public_query():
    return (
        select(Lot, PublicLot)
        .join(PublicLot, PublicLot.lot_id == Lot.id)
        .join(User, Lot.seller_id == User.id)
        .join(Application, Application.user_id == User.id)
        .join(Organisation, Organisation.id == User.organisation_id)
        .where(
            Lot.status == "published",
            Lot.metal.in_(METALS),
            PublicLot.version == Lot.version,
            PublicLot.confirmed_at >= now() - timedelta(days=30),
            User.status == "active",
            User.deleted_at.is_(None),
            ~User.email.endswith("@demo.example.com"),
            Application.status == "approved",
        )
    )


def public_lot(lot: Lot, publication: PublicLot) -> dict:
    # Never include private yard addresses, contacts, free-text specs, or organisation registration.
    return {
        "id": lot.id,
        "metal": lot.metal,
        "hs": lot.hs,
        "grade": lot.grade,
        "quantity_kg": lot.quantity_kg,
        "price_cents": lot.price_cents,
        "city": lot.seller.organisation.city,
        "company": lot.seller.organisation.name,
        "has_photo": bool(lot.photo_id),
        "confirmed_at": publication.confirmed_at,
    }


def empty(page=1):
    return {"items": [], "total": 0, "page": page, "pages": 1}


@router.get("/public/lots")
def browse(
    db: Db,
    settings: Config,
    q: SearchText = "",
    metal: MetalFilter = "all",
    sort: Sort = "newest",
    min_kg: Annotated[int, Query(ge=0, le=1_000_000_000)] = 0,
    page: PageNumber = 1,
):
    if settings.env == "demo":
        return empty(page)
    query = public_query().where(Lot.quantity_kg >= min_kg)
    for word in q.lower().split():
        query = query.where(
            or_(
                *(
                    func.lower(column).contains(word, autoescape=True)
                    for column in (
                        Lot.metal,
                        Lot.grade,
                        Organisation.name,
                        Organisation.city,
                    )
                )
            )
        )
    if metal != "all":
        query = query.where(Lot.metal == metal)
    return paginate(db, query.order_by(SORTS[sort], Lot.id), page, 12, public_lot)


@router.get("/public/lots/{lot_id}")
def detail(lot_id: str, db: Db, settings: Config):
    row = None if settings.env == "demo" else db.execute(public_query().where(Lot.id == lot_id)).first()
    if not row:
        raise AppError(404, "notFound")
    return public_lot(*row)


@router.get("/public/lots/{lot_id}/photo")
def photo(lot_id: str, db: Db, settings: Config):
    row = None if settings.env == "demo" else db.execute(public_query().where(Lot.id == lot_id)).first()
    content = photos.read(db, settings, row[0].photo_id) if row and row[0].photo_id else None
    if not content:
        raise AppError(404, "notFound")
    return Response(content, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@router.post("/my/lots/{lot_id}/public")
def confirm_public(lot_id: str, seller: Seller, db: Db, settings: Config) -> Ok:
    lot = owned(db, seller, lot_id)
    if settings.env == "demo" or seller.email.endswith("@demo.example.com"):
        raise AppError(403, "demoClosed")
    if lot.status != "published" or lot.metal not in METALS:
        raise AppError(409, "stateConflict")
    publication = db.get(PublicLot, lot.id)
    if not publication:
        publication = PublicLot(lot_id=lot.id, version=lot.version, confirmed_at=now())
        db.add(publication)
    else:
        publication.version, publication.confirmed_at = lot.version, now()
    audit(db, seller, "lot.public_confirmed", lot.id)
    db.commit()
    return Ok()


@router.delete("/my/lots/{lot_id}/public")
def revoke_public(lot_id: str, seller: Seller, db: Db) -> Ok:
    lot = owned(db, seller, lot_id)
    if publication := db.get(PublicLot, lot.id):
        db.delete(publication)
        audit(db, seller, "lot.public_revoked", lot.id)
        db.commit()
    return Ok()


class RequirementInput(Input):
    metal: Literal["Copper", "Aluminium", "Zinc"]
    grade: line(100, 2)
    quantity_kg: Annotated[int, Field(ge=1, le=1_000_000_000)]
    contamination: line(100, 0) = ""
    destination: line(100, 2)
    needed_by: date
    target_cents: Annotated[int, Field(ge=1, le=100_000_000)] | None = None
    public: bool = False
    status: Literal["open", "paused", "closed"] = "open"


class RequirementUpdate(RequirementInput):
    version: Annotated[int, Field(ge=1)]


def requirement_out(item: Requirement, private=False):
    data = {
        "id": item.id,
        "metal": item.metal,
        "grade": item.grade,
        "quantity_kg": item.quantity_kg,
        "destination": item.destination,
        "needed_by": item.needed_by,
        "contamination": item.contamination,
        "target_cents": item.target_cents,
        "updated_at": item.updated_at,
    }
    if private:
        data.update(status=item.status, public=item.public, version=item.version)
    return data


def active_requirements():
    return (
        select(Requirement)
        .join(User, Requirement.buyer_id == User.id)
        .join(Application, Application.user_id == User.id)
        .where(
            Requirement.status == "open",
            Requirement.metal.in_(METALS),
            Requirement.needed_by >= datetime.now(UTC).date(),
            User.status == "active",
            User.deleted_at.is_(None),
            Application.status == "approved",
        )
    )


@router.get("/public/requirements")
def requirements_public(db: Db, settings: Config, page: PageNumber = 1):
    if settings.env == "demo":
        return empty(page)
    query = active_requirements().where(
        Requirement.public.is_(True), ~User.email.endswith("@demo.example.com")
    )
    return paginate(
        db,
        query.order_by(Requirement.updated_at.desc(), Requirement.id),
        page,
        12,
        requirement_out,
    )


@router.get("/requirements")
def requirements(trader: Trader, db: Db, page: PageNumber = 1):
    query = (
        select(Requirement).where(Requirement.buyer_id == trader.id)
        if trader.role == "buyer"
        else active_requirements()
    )
    return paginate(
        db,
        query.order_by(Requirement.updated_at.desc(), Requirement.id),
        page,
        12,
        lambda item: requirement_out(item, trader.role == "buyer"),
    )


def check_requirement(db: Db, data: RequirementInput):
    metal = db.get(Metal, data.metal)
    if not metal or not metal.active or (data.status == "open" and data.needed_by < datetime.now(UTC).date()):
        raise AppError(422, "checkFields")


@router.post("/requirements", status_code=201)
def create_requirement(data: RequirementInput, buyer: Buyer, db: Db):
    check_requirement(db, data)
    item = Requirement(buyer_id=buyer.id, **data.model_dump())
    db.add(item)
    db.flush()
    audit(db, buyer, "requirement.created", item.id)
    db.commit()
    return requirement_out(item, True)


@router.put("/requirements/{item_id}")
def update_requirement(item_id: str, data: RequirementUpdate, buyer: Buyer, db: Db):
    item = db.get(Requirement, item_id)
    if not item or item.buyer_id != buyer.id:
        raise AppError(404, "notFound")
    if item.version != data.version:
        raise AppError(409, "versionConflict")
    check_requirement(db, data)
    for name, value in data.model_dump(exclude={"version"}).items():
        setattr(item, name, value)
    item.version += 1
    item.updated_at = now()
    audit(db, buyer, "requirement.updated", item.id)
    db.commit()
    return requirement_out(item, True)


@router.get("/requirements/{item_id}/matches")
def matches(item_id: str, buyer: Buyer, db: Db):
    item = db.get(Requirement, item_id)
    if not item or item.buyer_id != buyer.id:
        raise AppError(404, "notFound")
    if item.status != "open" or item.needed_by < datetime.now(UTC).date():
        return []
    query = (
        select(Lot)
        .join(User, Lot.seller_id == User.id)
        .where(
            Lot.status == "published",
            User.status == "active",
            Lot.metal == item.metal,
            Lot.quantity_kg >= item.quantity_kg,
            lot_search(item.grade),
        )
        .order_by(Lot.updated_at.desc())
        .limit(30)
    )
    return [
        {
            "id": lot.id,
            "metal": lot.metal,
            "grade": lot.grade,
            "quantity_kg": lot.quantity_kg,
            "city": lot.city,
            "price_cents": lot.price_cents,
        }
        for lot in db.scalars(query)
    ]
