"""Seller-side lot rules.

draft <-> published -> withdrawn. Every change adds a version. Drafts also keep up to 20 steps for undo and
redo; publishing clears them, because buyers may already have acted on what was published.
"""

from sqlalchemy import delete
from sqlalchemy.orm import Session

from . import mailer
from .accounts import audit
from .config import Settings
from .db import now
from .errors import AppError
from .models import DraftStep, Lot, LotRevision, Metal, Photo, User
from .schemas import LotFields, LotUpdate

CONTENT = ("metal", "grade", "quantity_kg", "price_cents", "city", "spec", "photo_id")
MAX_UNDO = 20


def search_text(metal: Metal, lot: Lot, company: str) -> str:
    """Buyers and sellers search in their own language."""
    names = [metal.name_en, metal.name_de, metal.name_hi, metal.synonyms]
    return " ".join([*names, metal.hs, lot.grade, lot.city, company]).casefold()


def _content(lot: Lot) -> dict:
    return {name: getattr(lot, name) for name in CONTENT}


def _apply(db: Session, lot: Lot, seller: User, content: dict, publish: bool = False) -> None:
    metal = db.get(Metal, content["metal"])
    # A switched-off metal stays usable for what is already there, but not for anything new.
    unchanged = lot.metal == content["metal"] and (lot.status == "published" or not publish)
    if not metal or not (metal.active or unchanged):
        raise AppError(422, "checkFields", {"metal": "metalUnavailable"})
    lot.material = metal
    for name in CONTENT:
        setattr(lot, name, content[name])
    if lot.photo_id:
        photo = db.get(Photo, lot.photo_id)
        if not photo or photo.owner_id != seller.id:
            raise AppError(422, "checkFields", {"photo_id": "invalidPhoto"})
        photo.attached = True
    lot.search_text = search_text(metal, lot, seller.organisation.name)


def _write_version(db: Session, lot: Lot, actor: User, action: str, **data) -> None:
    db.add(lot)
    db.flush()
    db.add(LotRevision(lot_id=lot.id, version=lot.version, status=lot.status, data=_content(lot)))
    audit(db, actor, f"lot.{action}", lot.id, version=lot.version, **data)


def _record(db: Session, lot: Lot, seller: User, action: str) -> Lot:
    _write_version(db, lot, seller, action)
    db.commit()
    return lot


def _clear_steps(db: Session, lot: Lot) -> None:
    db.execute(delete(DraftStep).where(DraftStep.lot_id == lot.id))
    lot.draft_first = lot.draft_step = lot.draft_last = 0


def _add_step(db: Session, lot: Lot) -> None:
    """Records the current content as the newest step, dropping anything that had been undone."""
    step = lot.draft_step + 1
    first = max(lot.draft_first or 1, step - MAX_UNDO)
    db.execute(delete(DraftStep).where(DraftStep.lot_id == lot.id, DraftStep.step >= step))
    db.execute(delete(DraftStep).where(DraftStep.lot_id == lot.id, DraftStep.step < first))
    db.add(DraftStep(lot_id=lot.id, step=step, data=_content(lot)))
    lot.draft_first, lot.draft_step, lot.draft_last = first, step, step


def owned(db: Session, seller: User, lot_id: str) -> Lot:
    lot = db.get(Lot, lot_id)
    if not lot or lot.seller_id != seller.id:  # Same answer, so other sellers' drafts stay unknown.
        raise AppError(404, "notFound")
    return lot


def _editable(db: Session, seller: User, lot_id: str, version: int) -> Lot:
    lot = owned(db, seller, lot_id)
    if lot.status == "withdrawn":
        raise AppError(409, "stateConflict")
    if lot.version != version:
        raise AppError(409, "versionConflict")
    lot.version += 1
    lot.updated_at = now()
    return lot


def create(db: Session, seller: User, data: LotFields) -> Lot:
    lot = Lot(seller_id=seller.id, status="draft", version=1, draft_first=0, draft_step=0, draft_last=0)
    _apply(db, lot, seller, data.model_dump(), publish=data.status == "published")
    lot.status = data.status
    if lot.status == "published":
        lot.published_at = now()
    db.add(lot)
    db.flush()
    if lot.status == "draft":
        _add_step(db, lot)
    return _record(db, lot, seller, "created")


def update(db: Session, seller: User, lot_id: str, data: LotUpdate) -> Lot:
    lot = _editable(db, seller, lot_id, data.version)
    was_draft = lot.status == "draft"
    _apply(db, lot, seller, data.model_dump(), publish=data.status == "published")
    lot.status = data.status
    if lot.status == "published":
        _clear_steps(db, lot)
        lot.published_at = lot.published_at or now()  # Editing doesn't move a lot back to the top.
        return _record(db, lot, seller, "published" if was_draft else "edited")
    _add_step(db, lot)
    return _record(db, lot, seller, "edited" if was_draft else "unpublished")


def move_step(db: Session, seller: User, lot_id: str, version: int, direction: int) -> Lot:
    lot = _editable(db, seller, lot_id, version)
    if not (lot.can_undo if direction < 0 else lot.can_redo):
        raise AppError(409, "stateConflict")
    lot.draft_step += direction
    _apply(db, lot, seller, db.get(DraftStep, (lot.id, lot.draft_step)).data)
    return _record(db, lot, seller, "undo" if direction < 0 else "redo")


def withdraw(db: Session, seller: User, lot_id: str, version: int) -> Lot:
    lot = _editable(db, seller, lot_id, version)
    _clear_steps(db, lot)
    lot.status = "withdrawn"
    return _record(db, lot, seller, "withdrawn")


def close(db: Session, lot: Lot, actor: User, action: str, **data) -> None:
    """Withdraws a lot on someone else's decision. The caller commits."""
    lot.version += 1
    lot.updated_at, lot.status = now(), "withdrawn"
    _clear_steps(db, lot)
    _write_version(db, lot, actor, action, **data)


def take_down(db: Session, settings: Settings, admin: User, lot_id: str, reason: str) -> Lot:
    lot = db.get(Lot, lot_id)
    if not lot:
        raise AppError(404, "notFound")
    if lot.status != "published":
        raise AppError(409, "stateConflict")
    close(db, lot, admin, "removed", reason=reason)
    mailer.lot_removed(db, settings, lot.seller, lot.grade, reason)
    db.commit()
    return lot
