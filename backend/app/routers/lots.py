"""A seller's own lots."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from sqlalchemy import select

from .. import listings
from ..deps import Db, approved
from ..models import Lot, LotRevision, User
from ..paging import PageNumber, SearchText, lot_search, paginate
from ..schemas import LotFields, LotUpdate, LotVersion, Page, RevisionOut, SellerLotOut
from .market import SORTS, MetalFilter, Sort

router = APIRouter(prefix="/api", tags=["seller lots"])
Seller = Annotated[User, Depends(approved("seller"))]


@router.get("/my/lots")
def my_lots(
    seller: Seller,
    db: Db,
    q: SearchText = "",
    metal: MetalFilter = "all",
    status: Literal["all", "draft", "published", "withdrawn"] = "all",
    sort: Sort = "newest",
    page: PageNumber = 1,
) -> Page[SellerLotOut]:
    query = select(Lot).where(Lot.seller_id == seller.id, lot_search(q))
    if metal != "all":
        query = query.where(Lot.metal == metal)
    if status != "all":
        query = query.where(Lot.status == status)
    order = Lot.updated_at.desc() if sort == "newest" else SORTS[sort]
    return Page(**paginate(db, query.order_by(order, Lot.id), page, 12, SellerLotOut.model_validate))


@router.post("/my/lots", status_code=201)
def create(data: LotFields, seller: Seller, db: Db) -> SellerLotOut:
    return SellerLotOut.model_validate(listings.create(db, seller, data))


@router.get("/my/lots/{lot_id}")
def get(lot_id: str, seller: Seller, db: Db) -> SellerLotOut:
    return SellerLotOut.model_validate(listings.owned(db, seller, lot_id))


@router.put("/my/lots/{lot_id}")
def update(lot_id: str, data: LotUpdate, seller: Seller, db: Db) -> SellerLotOut:
    return SellerLotOut.model_validate(listings.update(db, seller, lot_id, data))


@router.post("/my/lots/{lot_id}/undo")
def undo(lot_id: str, data: LotVersion, seller: Seller, db: Db) -> SellerLotOut:
    return SellerLotOut.model_validate(listings.move_step(db, seller, lot_id, data.version, -1))


@router.post("/my/lots/{lot_id}/redo")
def redo(lot_id: str, data: LotVersion, seller: Seller, db: Db) -> SellerLotOut:
    return SellerLotOut.model_validate(listings.move_step(db, seller, lot_id, data.version, 1))


@router.post("/my/lots/{lot_id}/withdraw")
def withdraw(lot_id: str, data: LotVersion, seller: Seller, db: Db) -> SellerLotOut:
    return SellerLotOut.model_validate(listings.withdraw(db, seller, lot_id, data.version))


@router.get("/my/lots/{lot_id}/history")
def history(lot_id: str, seller: Seller, db: Db) -> list[RevisionOut]:
    listings.owned(db, seller, lot_id)
    rows = db.scalars(
        select(LotRevision).where(LotRevision.lot_id == lot_id).order_by(LotRevision.version.desc()).limit(50)
    )
    return [RevisionOut(version=r.version, status=r.status, created_at=r.created_at, **r.data) for r in rows]
