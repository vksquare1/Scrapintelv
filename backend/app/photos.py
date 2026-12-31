"""Uploaded photos are decoded and saved again as JPEG.

That proves the file is an image, removes embedded data such as GPS positions, and limits its size.
"""

import threading
import warnings
from datetime import timedelta
from io import BytesIO

from PIL import Image, ImageOps
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import Settings
from .db import now
from .errors import AppError
from .models import Photo, new_id

MAX_BYTES = 5_000_000
MAX_PIXELS = 40_000_000
MAX_SIDE = 1600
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
