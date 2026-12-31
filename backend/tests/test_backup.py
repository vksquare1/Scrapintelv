import sqlite3
import zipfile
from io import BytesIO

import pytest
from conftest import PASSWORD
from PIL import Image

from app import backup, cli
from app.backup import BackupError
from app.main import create_app


@pytest.fixture
def settings(portal):
    return portal.app.state.settings


@pytest.fixture
def photo(seller):
    raw = BytesIO()
    Image.new("RGB", (30, 20), "orange").save(raw, "PNG")
    photo_id = seller.upload(raw.getvalue()).json()["id"]
    seller.add_lot(photo_id=photo_id, grade="Saved lot")
    return photo_id


def restart(portal, settings):
    """A new server on the same files, as after a restore."""
    portal.app = create_app(settings)
    portal.database = portal.app.state.database
    return portal


def test_backup_while_running_and_restore(portal, settings, seller, photo, tmp_path):
    path, missing = backup.create(settings)
    assert (path.parent, missing) == (tmp_path / "backups", 0)
    seller.add_lot(grade="Added later")
    portal.database.engine.dispose()

    aside, returned = backup.restore(settings, path, cli.migrate)
    portal = restart(portal, settings)
    try:
        assert returned == []
        assert (aside / "scrapintel.db").exists() or (aside / settings.database_path.name).exists()
        assert seller.http.cookies and portal.browser().get("/my/lots").status_code == 401
        again = portal.browser()
        assert again.http.get("/api/auth/session", cookies=dict(seller.http.cookies)).json()["user"] is None
        assert again.login("seller@example.com", PASSWORD).status_code == 200
        assert [lot["grade"] for lot in again.get("/my/lots").json()["items"]] == ["Saved lot"]
        assert again.get(f"/photos/{photo}").content.startswith(b"\xff\xd8")
    finally:
        portal.database.engine.dispose()
    with sqlite3.connect(aside / settings.database_path.name) as old:
        assert old.execute("SELECT count(*) FROM lots").fetchone() == (2,)
    old.close()
    assert not list(tmp_path.glob("restoring-*")) and not list((tmp_path / "backups").glob("*.partial"))


def test_restore_refuses_while_the_server_runs(portal, settings, seller):
    path, _ = backup.create(settings)
    before = settings.database_path.read_bytes()
    with backup.lock(settings):
        with pytest.raises(BackupError, match="Stop the server"):
            backup.restore(settings, path, cli.migrate)
        with pytest.raises(BackupError, match="Stop the server"):
            backup.lock(settings)
    assert settings.database_path.read_bytes() == before
    backup.lock(settings).close()


def test_restore_reports_accounts_deleted_since(portal, settings, seller):
    path, _ = backup.create(settings)
    with portal.database.writer() as db:
        db.connection().exec_driver_sql(
            "UPDATE users SET deleted_at = '2026-01-01', email = 'gone@invalid' WHERE role = 'seller'"
        )
        db.commit()
    portal.database.engine.dispose()
    assert backup.restore(settings, path, cli.migrate)[1] == ["seller@example.com"]


def damaged(path, target, change):
    with zipfile.ZipFile(path) as source, zipfile.ZipFile(target, "w") as copy:
        for name in source.namelist():
            copy.writestr(name, source.read(name))
        change(copy)
    return target


def test_bad_files_change_nothing(portal, settings, seller, tmp_path):
    path, _ = backup.create(settings)
    portal.database.engine.dispose()
    before = settings.database_path.read_bytes()
    text = tmp_path / "text.zip"
    text.write_text("not a zip")
    cut = tmp_path / "cut.zip"
    cut.write_bytes(path.read_bytes()[:-400])
    escape = damaged(path, tmp_path / "escape.zip", lambda z: z.writestr("../outside.txt", "x"))
    broken = tmp_path / "broken.zip"
    with zipfile.ZipFile(broken, "w") as archive:
        archive.writestr("scrapintel.db", b"SQLite format 3\x00" + b"x" * 5000)
    newer = tmp_path / "newer.zip"
    with zipfile.ZipFile(path) as source:
        source.extract("scrapintel.db", tmp_path / "newer")
    with sqlite3.connect(tmp_path / "newer" / "scrapintel.db") as db:
        db.execute("UPDATE alembic_version SET version_num = '9999'")
    db.close()
    with zipfile.ZipFile(newer, "w") as archive:
        archive.write(tmp_path / "newer" / "scrapintel.db", "scrapintel.db")
    for bad in (text, cut, escape, broken, newer, tmp_path / "absent.zip"):
        with pytest.raises(BackupError):
            backup.restore(settings, bad, cli.migrate)
    assert settings.database_path.read_bytes() == before
    assert not (tmp_path / "outside.txt").exists()
    assert not list(tmp_path.glob("restoring-*")) and not list(tmp_path.glob("replaced-*"))


def test_a_file_in_use_puts_everything_back(settings, portal, photo, monkeypatch):
    path, _ = backup.create(settings)
    portal.database.engine.dispose()
    real, calls = backup.Path.rename, []

    def rename(self, target):
        calls.append(self)
        if len(calls) == 3:
            raise PermissionError("in use")
        return real(self, target)

    monkeypatch.setattr(backup.Path, "rename", rename)
    with pytest.raises(BackupError, match="Nothing was changed"):
        backup.restore(settings, path, cli.migrate)
    assert settings.database_path.exists() and (settings.upload_path / f"{photo}.jpg").exists()
    assert not list(settings.database_path.parent.glob("replaced-*"))


def test_restore_onto_a_new_computer(settings, portal, photo, tmp_path):
    path, _ = backup.create(settings)
    fresh = settings.model_copy(update={"database_path": tmp_path / "new" / "scrapintel.db"})
    aside, _ = backup.restore(fresh, path, cli.migrate)
    assert aside is None and (fresh.upload_path / f"{photo}.jpg").exists()


def test_backup_without_a_database(settings, tmp_path):
    with pytest.raises(BackupError, match="no database"):
        backup.create(settings.model_copy(update={"database_path": tmp_path / "none" / "x.db"}))
