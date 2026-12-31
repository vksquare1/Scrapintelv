from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import Select, func, select

from .. import bookings
from ..deps import Db, approved
from ..models import Application, Booking, ContactRequest, Lot, PrivacyRequest, SavedLot, User
from .bookings import WAITING_FOR
from .market import visible_lots

router = APIRouter(prefix="/api", tags=["overview"])


@router.get("/overview")
def overview(
    user: Annotated[User, Depends(approved("buyer", "seller", "inspector", "admin"))], db: Db
) -> dict[str, int]:
    """The numbers on each role's start page."""

    def count(query: Select) -> int:
        return db.scalar(select(func.count()).select_from(query.subquery()))

    booked = select(Booking.id).where(bookings.visible_to(user))
    result = {
        "openBookings": count(booked.where(Booking.status.not_in(bookings.FINISHED))),
        "yourTurn": count(booked.where(Booking.status.in_(WAITING_FOR[user.role]))),
        "reports": count(booked.where(Booking.status == "submitted")),
    }
    if user.role in ("buyer", "seller"):
        mine = ContactRequest.buyer_id if user.role == "buyer" else ContactRequest.seller_id
        waiting = select(ContactRequest.id).where(mine == user.id, ContactRequest.status == "requested")
        result["waitingRequests"] = count(waiting)
    if user.role == "seller":
        own = select(Lot.id).where(Lot.seller_id == user.id)
        result["publishedLots"] = count(own.where(Lot.status == "published"))
        result["drafts"] = count(own.where(Lot.status == "draft"))
    if user.role == "buyer":
        visible = visible_lots().with_only_columns(Lot.id)
        saved = visible.join(SavedLot, SavedLot.lot_id == Lot.id).where(SavedLot.user_id == user.id)
        result |= {"publishedLots": count(visible), "saved": count(saved)}
    if user.role == "admin":
        pending = select(Application.id).join(Application.user)
        pending = pending.where(User.email_verified_at.is_not(None), Application.status == "pending")
        result["pendingApplications"] = count(pending)
        waiting = select(PrivacyRequest.id).where(PrivacyRequest.status == "pending")
        result["privacy"] = count(waiting)
    return result
