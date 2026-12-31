"""Local stand-in for a mailbox. In development, which is limited to loopback addresses, or for
administrators of the demo."""

from fastapi import APIRouter
from sqlalchemy import select

from ..deps import Db
from ..models import OutboxEmail
from ..schemas import OutboxOut

router = APIRouter(prefix="/api/dev", tags=["development"])


@router.get("/outbox")
def outbox(db: Db) -> list[OutboxOut]:
    rows = db.scalars(select(OutboxEmail).order_by(OutboxEmail.created_at.desc()).limit(50))
    return [OutboxOut.model_validate(row) for row in rows]
