from datetime import datetime

from fastapi import APIRouter
from sqlalchemy import select

from .. import notices
from ..deps import CurrentUser, Db
from ..models import Notice
from ..paging import PageNumber, paginate
from ..schemas import NoticeOut, NoticePage, NoticesSeen, Ok

router = APIRouter(prefix="/api/notices", tags=["notifications"])


@router.get("")
def list_notices(user: CurrentUser, db: Db, unread: bool = False, page: PageNumber = 1) -> NoticePage:
    query = select(Notice).where(Notice.user_id == user.id)
    if unread:
        query = query.where(Notice.read_at.is_(None))
    query = query.order_by(Notice.created_at.desc(), Notice.id)
    return NoticePage(
        **paginate(db, query, page, 20, NoticeOut.model_validate), unread=notices.unread(db, user)
    )


@router.get("/unread")
def unread(user: CurrentUser, db: Db) -> dict[str, int]:
    return {"unread": notices.unread(db, user)}


@router.post("/read")
def read_all(data: NoticesSeen, user: CurrentUser, db: Db) -> Ok:
    until: datetime = data.until
    notices.mark_all_read(db, user, until)
    return Ok()


@router.post("/{notice_id}/read")
def read(notice_id: str, user: CurrentUser, db: Db) -> Ok:
    notices.mark_read(db, user, notice_id)
    return Ok()
