"""Usage: python -m app.cli {serve,migrate,create-admin,seed-demo,backup,restore}"""

import argparse
import getpass
import logging
import os
import secrets
import sys
from datetime import timedelta
from pathlib import Path

import uvicorn
from alembic import command
from alembic.config import Config as AlembicConfig
from alembic.script import ScriptDirectory
from sqlalchemy import delete, func, select, text
from sqlalchemy.engine import make_url

from . import backup, listings, photos
from .accounts import audit, find_user
from .bookings import today
from .config import BACKEND, ROOT, Settings, get_settings
from .db import Database, now
from .main import create_app
from .models import COUNTRY, Application, Lot, MarketPrice, Organisation, User, UserSession
from .schemas import EMAIL, LotFields
from .security import hasher, password_ok, verify_password

DEMO = [
    ("buyer", "Buyer India A", "Pune", "buyer-a"),
    ("buyer", "Buyer India B", "Delhi", "buyer-b"),
    ("seller", "Rhein Metal Demo", "Duisburg", "seller-a"),
    ("seller", "Bavaria Metals Demo", "Nürnberg", "seller-b"),
    ("inspector", "Inspector West", "Duisburg", "inspector-a"),
    ("inspector", "Inspector South", "Nürnberg", "inspector-b"),
    ("admin", "ScrapIntel Operations", "Duisburg", "admin"),
]

DEMO_LOTS = [
    ("seller-a", "Copper", "Millberry", 24, 6290, "asset-06.jpg"),
    ("seller-a", "Zinc", "Zinc die-cast scrap", 19, 1370, "asset-04.jpg"),
    ("seller-b", "Aluminium", "6063 extrusion", 38, 1620, "asset-05.jpg"),
]


# EUR per tonne, newest first, one week apart
DEMO_PRICES = {
    "Copper": (8700, 8640, 8720),
    "Aluminium": (2400, 2385, 2350),
    "Zinc": (2740, 2760, 2715),
}


def migrate(settings: Settings) -> None:
    settings.database_path.parent.mkdir(parents=True, exist_ok=True)
    config = AlembicConfig()
    config.set_main_option("script_location", str(BACKEND / "migrations"))
    config.attributes["url"] = settings.database_url
    if (
        settings.database_dsn
        and make_url(settings.database_url).username.split(".")[0] == "scrapintel_runtime"
    ):
        # The hosted/runtime account cannot change schema. Require the owner-applied revision.
        database = Database(settings.database_url)
        try:
            with database.reader() as db:
                version = db.scalar(text("SELECT version_num FROM alembic_version"))
                if version != ScriptDirectory.from_config(config).get_current_head():
                    sys.exit("Sandbox schema revision differs from application; operator migration required.")
        finally:
            database.engine.dispose()
        return
    command.upgrade(config, "head")


def _add_user(db, role: str, name: str, city: str, email: str, password_hash: str) -> User:
    organisation = Organisation(
        name=name, city=city, country=COUNTRY[role], registration="Created by operator"
    )
    user = User(
        organisation=organisation, email=email, password_hash=password_hash, role=role, name=name,
        phone="+49 000 000000", email_verified_at=now(),
    )  # fmt: skip
    if role != "admin":
        user.application = Application(details="Demo account", status="approved", reviewed_at=now())
    db.add(user)
    db.flush()
    audit(db, None, "account.created_by_operator", user.id, role=role)
    return user


def create_admin(settings: Settings, email: str, name: str) -> None:
    email = email.strip().lower()
    if not EMAIL.fullmatch(email):
        sys.exit("That is not a valid email address.")
    if settings.env == "pilot" and email not in settings.pilot_allowed_emails:
        sys.exit("The pilot administrator must be on the approved email list.")
    password = getpass.getpass("Password (at least 10 characters): ")
    if password != getpass.getpass("Repeat password: "):
        sys.exit("The passwords don't match.")
    if not password_ok(password, email):
        sys.exit("Choose a longer or less common password that doesn't contain your email name.")
    with Database(settings.database_url).writer() as db:
        if find_user(db, email):
            sys.exit("An account with this email already exists.")
        _add_user(db, "admin", name, "Duisburg", email, hasher.hash(password))
        db.commit()
    print(f"Administrator {email} created.")


def seed_demo(settings: Settings) -> None:
    if settings.env not in ("development", "demo"):
        sys.exit("Demo accounts can only be created in development or in the demo.")
    password = settings.demo_password or f"demo-{secrets.token_urlsafe(9)}"
    password_hash = hasher.hash(password)
    admin_hash = hasher.hash(settings.demo_admin_password) if settings.demo_admin_password else password_hash
    created = []
    with Database(settings.database_url).writer() as db:
        for role, name, city, key in DEMO:
            email = f"{key}@demo.example.com"
            existing = find_user(db, email)
            if not existing:
                _add_user(db, role, name, city, email, admin_hash if role == "admin" else password_hash)
                created.append(email)
            elif settings.shared_sandbox:
                # Hosted credentials are controlled by Render secrets, not public account settings.
                expected = settings.demo_admin_password if role == "admin" else password
                if not verify_password(existing.password_hash, expected):
                    existing.password_hash = admin_hash if role == "admin" else password_hash
                    db.execute(delete(UserSession).where(UserSession.user_id == existing.id))
        db.commit()
    seed_lots(settings)
    seed_prices(settings)
    if not created:
        print("The demo accounts already exist; their passwords are unchanged.")
        return
    print("Created:", *created, sep="\n  ")
    if settings.env == "demo":
        return  # The passwords are in the settings, and must not end up in the log.
    print(f"Password for all of them: {password}\nIt is shown only once.")


def seed_lots(settings: Settings) -> None:
    """Gives demo sellers without any lots something to show."""
    with Database(settings.database_url).writer() as db:
        for key in ("seller-a", "seller-b"):
            seller = find_user(db, f"{key}@demo.example.com")
            if db.scalar(select(func.count()).select_from(Lot).where(Lot.seller_id == seller.id)):
                continue
            for owner, metal, grade, tonnes, euros, image in DEMO_LOTS:
                if owner != key:
                    continue
                source = (ROOT / "assets" / image).read_bytes()
                photo = photos.store(db, settings, seller.id, photos.normalise(source))
                fields = LotFields(
                    metal=metal, grade=grade, quantity_kg=tonnes * 1000, price_cents=euros * 100,
                    city=seller.organisation.city, photo_id=photo.id, status="published",
                    spec="Example lot with a declared grade. Agree composition before buying.",
                )  # fmt: skip
                listings.create(db, seller, fields)
                print(f"Example lot added: {grade}")


def seed_prices(settings: Settings) -> None:
    """Made-up reference prices, labelled as such, while there are none."""
    with Database(settings.database_url).writer() as db:
        if db.scalar(select(func.count()).select_from(MarketPrice)):
            return
        admin = find_user(db, "admin@demo.example.com")
        for metal, prices in DEMO_PRICES.items():
            for weeks, euros in enumerate(prices):
                day = today() - timedelta(weeks=weeks)
                db.add(MarketPrice(metal=metal, price_cents=euros * 100, observed_on=day, created_by=admin.id,
                                   source="Made-up example, not market data"))  # fmt: skip
        db.commit()
    print("Example reference prices added.")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("serve", help="apply migrations and start the server")
    commands.add_parser("migrate", help="apply database migrations")
    commands.add_parser("seed-demo", help="create demo accounts (development only)")
    admin = commands.add_parser("create-admin", help="create an administrator")
    admin.add_argument("--email", required=True)
    admin.add_argument("--name", default="Administrator")
    save = commands.add_parser("backup", help="write the database and photos to one ZIP file")
    save.add_argument("--to", type=Path, help="folder for the file (default: data/backups)")
    load = commands.add_parser("restore", help="replace the current data with a backup")
    load.add_argument("file", type=Path)
    args = parser.parse_args()

    try:
        run(args, get_settings())
    except backup.BackupError as exc:
        sys.exit(str(exc))


def from_here(path: Path) -> Path:
    """npm starts this in backend/, but people type paths relative to where they are."""
    return Path(os.environ.get("INIT_CWD", ".")) / path


def make_backup(settings: Settings, folder: Path | None) -> None:
    path, missing = backup.create(settings, folder and from_here(folder))
    print(f"Backup written: {path.resolve()}")
    if missing:
        print(f"Warning: {missing} photos have no file on disk and are not in the backup.")
    print("It contains personal data and password hashes. Keep a copy on another device, protected.")


def restore_backup(settings: Settings, file: Path) -> None:
    aside, returned = backup.restore(settings, from_here(file), migrate)
    print(f"Restored from {file}. Everyone has to sign in again.")
    if aside:
        print(f"The replaced data is in {aside}")
    if returned:
        print("These accounts were deleted after the backup and are back. Delete them again:")
        print(*returned, sep="\n  ")


def run(args: argparse.Namespace, settings: Settings) -> None:
    if settings.database_dsn and args.command in ("backup", "restore"):
        sys.exit("SQLite backup/restore is disabled for Supabase. Use approved PostgreSQL backup tooling.")
    if args.command == "backup":
        return make_backup(settings, args.to)
    if args.command == "restore":
        return restore_backup(settings, args.file)
    running = backup.lock(settings) if args.command == "serve" else None
    migrate(settings)
    if args.command == "create-admin":
        create_admin(settings, args.email, args.name)
    elif args.command == "seed-demo":
        seed_demo(settings)
    elif args.command == "serve":
        if settings.env == "demo":
            seed_demo(settings)
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
        print(f"ScrapIntel: {settings.public_url}")
        # proxy_headers off: otherwise a client could forge its address and dodge the rate limits. Behind a
        # proxy, as in the demo, all visitors therefore share one limit.
        uvicorn.run(create_app(settings), host=settings.host, port=settings.port, proxy_headers=False,
                    access_log=False)  # fmt: skip
        running.close()


if __name__ == "__main__":
    main()
