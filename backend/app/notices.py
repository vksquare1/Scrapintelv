"""In-app notifications. Written in the same transaction as the change they tell about.

Only the kind is stored, not a sentence: the interface shows it in the reader's language.
"""

from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from .db import now
from .errors import AppError
from .models import Notice, User

KINDS = (
    "applicationSubmitted", "applicationApproved", "applicationRejected", "contactRequested",
    "contactAccepted", "contactDeclined", "bookingPaid", "bookingForLot", "bookingCancelled",
    "bookingMoved", "bookingAssigned", "bookingAccepted", "bookingDeclined", "reportReady",
    "subscriptionStarted", "lotRemoved", "deletionRequested", "deletionRejected",
)  # fmt: skip


def add(db: Session, user: User, kind: str, link: str, detail: str = "") -> None:
    if kind not in KINDS:
        raise ValueError(kind)
    db.add(Notice(user_id=user.id, kind=kind, detail=detail[:200], link=link))


def unread(db: Session, user: User) -> int:
    return db.scalar(select(func.count()).where(Notice.user_id == user.id, Notice.read_at.is_(None)))


def mark_read(db: Session, user: User, notice_id: str) -> None:
    notice = db.get(Notice, notice_id)
    if not notice or notice.user_id != user.id:
        raise AppError(404, "notFound")
    notice.read_at = notice.read_at or now()
    db.commit()


def mark_all_read(db: Session, user: User, until: datetime) -> None:
    """Only what the person had on screen; anything newer stays unread."""
    mine = (Notice.user_id == user.id, Notice.read_at.is_(None), Notice.created_at <= until)
    db.execute(update(Notice).where(*mine).values(read_at=now()))
    db.commit()
