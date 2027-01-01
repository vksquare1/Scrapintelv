"""Uploaded photos are decoded and saved again as JPEG.

That proves the file is an image, removes embedded data such as GPS positions, and limits its size.
"""

import threading
import warnings
from datetime import timedelta
from io import BytesIO

from PIL import Image, ImageOps
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import Settings
from .db import now
from .errors import AppError
from .models import Photo, PhotoBlob, new_id

MAX_BYTES = 5_000_000
MAX_PIXELS = 40_000_000
MAX_SIDE = 1600
SANDBOX_BLOB_QUOTA = 32_000_000  # protect limited free-tier sandbox storage
# A large photo needs about 200 MB while it is decoded, so only a few at a time.
DECODING = threading.BoundedSemaphore(2)


def normalise(raw: bytes) -> bytes:
    with DECODING:
        return _normalise(raw)


def _normalise(raw: bytes) -> bytes:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", Image.DecompressionBombWarning)
            image = Image.open(BytesIO(raw), formats=["JPEG", "PNG", "WEBP"])
        if image.width * image.height > MAX_PIXELS:  # Known from the header, before decoding.
            raise AppError(422, "photoTooLarge")
        image = ImageOps.exif_transpose(image)
        image.thumbnail((MAX_SIDE, MAX_SIDE))
        image = image.convert("RGBA")
        flat = Image.new("RGB", image.size, "white")
        flat.paste(image, mask=image.getchannel("A"))
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise AppError(422, "invalidPhoto") from exc
    result = BytesIO()
    flat.save(result, "JPEG", quality=85, optimize=True)
    return result.getvalue()


def path_of(settings: Settings, photo_id: str):
    return settings.upload_path / f"{photo_id}.jpg"


def read(db: Session, settings: Settings, photo_id: str) -> bytes | None:
    if settings.database_dsn:
        blob = db.get(PhotoBlob, photo_id)
        return blob.content if blob else None
    path = path_of(settings, photo_id)
    return path.read_bytes() if path.is_file() else None


def store(db: Session, settings: Settings, owner_id: str, content: bytes) -> Photo:
    yesterday = now() - timedelta(days=1)
    unused = db.scalars(
        select(Photo).where(
            Photo.owner_id == owner_id, Photo.attached.is_(False), Photo.created_at < yesterday
        )
    ).all()
    for old in unused:
        db.delete(old)
    photo = Photo(id=new_id(), owner_id=owner_id)
    db.add(photo)
    if settings.database_dsn:
        db.flush()
        used = db.scalar(select(func.coalesce(func.sum(func.length(PhotoBlob.content)), 0)))
        if not content or len(content) > MAX_BYTES or used + len(content) > SANDBOX_BLOB_QUOTA:
            db.rollback()
            raise AppError(422, "photoTooLarge")
        db.add(PhotoBlob(photo_id=photo.id, content=content))
        db.commit()
        return photo
    settings.upload_path.mkdir(parents=True, exist_ok=True)
    path = path_of(settings, photo.id)
    path.write_bytes(content)
    try:
        db.commit()
    except Exception:
        path.unlink(missing_ok=True)
        raise
    for old in unused:
        path_of(settings, old.id).unlink(missing_ok=True)
    return photo
