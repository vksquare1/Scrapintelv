"""What administrators can change without a developer: metals, service fees and display rates.

A metal is never deleted, because lots, bookings and prices refer to it. Switched off, it can't be chosen for
new lots; lots already published with it stay. Fees apply from the next booking or subscription payment: a
booking keeps the fee it was made with.
"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .accounts import audit
from .bookings import today
from .db import now
from .errors import AppError
from .listings import search_text
from .models import Lot, Metal, PlatformSettings, User, new_id
from .schemas import FeesInput, MetalInput, MetalUpdate

NAMES = ("name_en", "name_de", "name_hi")


def metals(db: Session) -> list[Metal]:
    return list(db.scalars(select(Metal).order_by(Metal.position, Metal.code)))


def _check_names(db: Session, data: MetalInput, code: str | None = None) -> None:
    """Two metals with the same name couldn't be told apart in a list."""
    for other in metals(db):
        for name in NAMES:
            if other.code != code and getattr(other, name).casefold() == getattr(data, name).casefold():
                raise AppError(422, "checkFields", {name: "nameTaken"})


def add_metal(db: Session, admin: User, data: MetalInput) -> Metal:
    _check_names(db, data)
    last = db.scalar(select(func.max(Metal.position))) or 0
    metal = Metal(code=new_id()[:8], position=last + 1, version=1, **data.model_dump())
    db.add(metal)
    audit(db, admin, "metal.added", metal.code, name=metal.name_en, hs=metal.hs)
    db.commit()
    return metal


def update_metal(db: Session, admin: User, code: str, data: MetalUpdate) -> Metal:
    metal = db.get(Metal, code)
    if not metal:
        raise AppError(404, "notFound")
    if metal.version != data.version:
        raise AppError(409, "versionConflict")
    _check_names(db, data, code)
    if metal.active and not data.active and not any(m.active for m in metals(db) if m.code != code):
        raise AppError(409, "lastMetal")
    new = data.model_dump(exclude={"version"})
    changes = {k: f"{getattr(metal, k)} → {v}" for k, v in new.items() if getattr(metal, k) != v}
    for name, value in new.items():
        setattr(metal, name, value)
    metal.version += 1
    db.flush()
    for lot in db.scalars(select(Lot).where(Lot.metal == code, Lot.search_text != "")).unique():
        lot.search_text = search_text(metal, lot, lot.seller.organisation.name)
    audit(db, admin, "metal.changed", code, name=metal.name_en, **{f"new_{k}": v for k, v in changes.items()})
    db.commit()
    return metal


def settings(db: Session) -> PlatformSettings:
    return db.get(PlatformSettings, 1)


def update_settings(db: Session, admin: User, data: FeesInput) -> PlatformSettings:
    current = settings(db)
    if current.version != data.version:
        raise AppError(409, "versionConflict")
    if data.rates_date > today():
        raise AppError(422, "checkFields", {"rates_date": "dateInFuture"})
    new = data.model_dump(exclude={"version"})
    changes = {k: f"{getattr(current, k)} → {v}" for k, v in new.items() if getattr(current, k) != v}
    for name, value in new.items():
        setattr(current, name, value)
    current.version += 1
    current.updated_at = now()
    audit(db, admin, "fees.changed", None, **changes)
    db.commit()
    return current
