"""Cloud storage adapter tested with isolated SQLite, not a shared provider or credential."""

from io import BytesIO

from PIL import Image
from pydantic import SecretStr

from app.models import PhotoBlob


def test_photo_blob_access_and_persistence(portal, seller, buyer):
    # Force the cloud photo storage branch while retaining the isolated test database.
    settings = portal.app.state.settings
    portal.app.state.settings = settings.model_copy(update={"database_dsn": SecretStr("fixture-only")})
    source = BytesIO()
    Image.new("RGB", (30, 30), "orange").save(source, "PNG")
    upload = seller.upload(source.getvalue())
    assert upload.status_code == 201
    photo = upload.json()["id"]
    assert not (settings.upload_path / f"{photo}.jpg").exists()
    with portal.database.reader() as db:
        assert db.get(PhotoBlob, photo).content.startswith(b"\xff\xd8")
    assert buyer.get(f"/photos/{photo}").status_code == 404
    assert seller.get(f"/photos/{photo}").status_code == 200
    seller.add_lot(photo_id=photo)
    response = buyer.get(f"/photos/{photo}")
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/jpeg"
    assert response.content.startswith(b"\xff\xd8")
