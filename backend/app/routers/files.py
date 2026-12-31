"""Photo upload and download."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from .. import bookings, photos
from ..deps import Config, CurrentUser, Db, approved, limit
from ..errors import AppError
from ..models import Booking, Lot, Photo, Report, ReportPhoto, User
from ..schemas import PhotoOut
from .market import visible_lots

router = APIRouter(prefix="/api/photos", tags=["photos"])


async def raw_body(request: Request) -> bytes:
    return await request.body()


@router.post("", status_code=201, dependencies=[limit("photo", 60, 3600)])
def upload(
    # First, so a slow upload finishes before the sign-in check opens a database transaction.
    raw: Annotated[bytes, Depends(raw_body)],
    user: Annotated[User, Depends(approved("seller", "inspector"))],
    db: Db,
    settings: Config,
) -> PhotoOut:
    user_id = user.id
    db.rollback()  # Release the write lock while the image is processed.
    content = photos.normalise(raw)
    return PhotoOut(id=photos.store(db, settings, user_id, content).id)


def _may_view(db: Session, user: User, photo: Photo) -> bool:
    if photo.owner_id == user.id:
        return True
    if user.approval != "approved":
        return False
    if user.role == "buyer" and db.scalar(visible_lots().where(Lot.photo_id == photo.id).limit(1)):
        return True
    if user.role == "admin" and db.scalar(
        select(Lot.id).where(Lot.photo_id == photo.id, Lot.status != "draft").limit(1)
    ):
        return True
    in_report = select(Report.booking_id).join(ReportPhoto).where(ReportPhoto.photo_id == photo.id)
    if user.role != "admin":
        in_report = in_report.where(Report.status == "submitted")
    booking = select(Booking.id).where(
        bookings.visible_to(user), or_(Booking.photo_id == photo.id, Booking.id.in_(in_report))
    )
    return db.scalar(booking.limit(1)) is not None


@router.get("/{photo_id}")
def download(photo_id: str, user: CurrentUser, db: Db, settings: Config) -> FileResponse:
    record = db.get(Photo, photo_id)
    path = photos.path_of(settings, record.id) if record and _may_view(db, user, record) else None
    if not path or not path.is_file():
        raise AppError(404, "notFound")
    # A photo never changes, but access can end, so browsers keep it only briefly.
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=300"})
