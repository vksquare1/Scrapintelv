import re
import shutil

import pytest
from argon2 import PasswordHasher
from fastapi.testclient import TestClient

from app import accounts, cli, security
from app.bookings import today
from app.config import Settings
from app.db import Database
from app.main import create_app
from app.models import OutboxEmail

PASSWORD = "Correct-Horse-7"
ORIGIN = "http://127.0.0.1:4183"
LOT = {
    "metal": "Copper", "grade": "Millberry", "quantity_kg": 24_500, "price_cents": 629_000,
    "city": "Duisburg", "spec": "Bright wire, unalloyed", "status": "published",
}  # fmt: skip


@pytest.fixture(scope="session", autouse=True)
def cheap_hashing():
    fast = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1)
    security.hasher = accounts.hasher = cli.hasher = fast
    accounts.DUMMY_HASH = fast.hash("dummy")


@pytest.fixture(scope="session")
def migrated(tmp_path_factory):
    """A real migrated database, copied for each test."""
    path = tmp_path_factory.mktemp("template") / "template.db"
    settings = Settings(_env_file=None, env="development", database_path=path)
    cli.migrate(settings)
    database = Database(settings.database_url)
    with database.writer() as db:
        password_hash = security.hasher.hash(PASSWORD)
        cli._add_user(db, "admin", "Operations", "Duisburg", "admin@example.com", password_hash)
        db.commit()
    database.engine.dispose()  # Folds the write-ahead log into the file before it is copied.
    return path


class Portal:
    """Drives the app the way browsers do."""

    def __init__(self, app):
        self.app = app
        self.database = app.state.database

    def browser(self) -> Browser:
        return Browser(self)

    def emails(self, recipient: str) -> list[OutboxEmail]:
        with self.database.reader() as db:
            query = db.query(OutboxEmail).filter_by(recipient=recipient).order_by(OutboxEmail.created_at)
            return query.all()

    def link_token(self, recipient: str) -> str:
        return re.search(r"#token=(\S+)", self.emails(recipient)[-1].body).group(1)


class Browser:
    def __init__(self, portal: Portal):
        self.portal = portal
        self.http = TestClient(portal.app, base_url=ORIGIN, raise_server_exceptions=False)
        self.csrf = ""
        self.origin = ORIGIN

    def call(self, method: str, path: str, data=None, **headers):
        headers = {"Origin": self.origin, "X-CSRF-Token": self.csrf} | {
            k.replace("_", "-"): v for k, v in headers.items()
        }
        return self.http.request(method, f"/api{path}", json=data, headers=headers)

    def post(self, path, data=None, **headers):
        return self.call("POST", path, data, **headers)

    def get(self, path):
        return self.call("GET", path)

    def login(self, email, password=PASSWORD):
        response = self.post("/auth/login", {"email": email, "password": password})
        if response.status_code == 200:
            self.csrf = response.json()["csrf"]
        return response

    def register(self, email="buyer@example.com", **changes):
        data = {
            "role": "buyer", "name": "Asha Rao", "email": email, "phone": "+91 20 5555 0100",
            "password": PASSWORD, "company": "Pune Metals", "city": "Pune", "registration": "REG-1",
            "details": "We import copper scrap.",
        }  # fmt: skip
        return self.post("/auth/register", data | changes)

    def join(self, email="buyer@example.com", **changes):
        """Register, confirm the email and sign in."""
        assert self.register(email, **changes).status_code == 202
        token = self.portal.link_token(email)
        assert self.post("/auth/verify-email", {"token": token, "password": PASSWORD}).status_code == 200
        assert self.login(email).status_code == 200
        return self

    def trader(self, email, role, admin, **changes):
        """Join and get approved."""
        self.join(email, role=role, **changes)
        row = admin.get(f"/admin/applications?q={email}").json()["items"][0]
        decision = admin.post(f"/admin/applications/{row['id']}/decision", {"status": "approved"})
        assert decision.status_code == 200
        return self

    def add_lot(self, **changes):
        response = self.post("/my/lots", LOT | changes)
        assert response.status_code == 201, response.text
        return response.json()

    def upload(self, content: bytes, content_type="image/png"):
        headers = {"Origin": self.origin, "X-CSRF-Token": self.csrf, "Content-Type": content_type}
        return self.http.post("/api/photos", content=content, headers=headers)


@pytest.fixture
def make_portal(migrated, tmp_path):
    engines = []

    def make(**options):
        path = tmp_path / "test.db"
        shutil.copy(migrated, path)
        options = {"rate_limits": False} | options
        app = create_app(Settings(_env_file=None, env="development", database_path=path, **options))
        engines.append(app.state.database.engine)
        return Portal(app)

    yield make
    for engine in engines:
        engine.dispose()


@pytest.fixture
def portal(make_portal):
    return make_portal()


@pytest.fixture
def admin(portal):
    browser = portal.browser()
    assert browser.login("admin@example.com").status_code == 200
    return browser


@pytest.fixture
def seller(portal, admin):
    return portal.browser().trader("seller@example.com", "seller", admin, company="Rhein Metall")


@pytest.fixture
def buyer(portal, admin):
    return portal.browser().trader("buyer@example.com", "buyer", admin)


@pytest.fixture
def inspector(portal, admin):
    return portal.browser().trader("inspector@example.com", "inspector", admin, city="Duisburg")


@pytest.fixture
def lot(seller, buyer):
    """A published lot whose seller has accepted the buyer's contact request."""
    lot = seller.add_lot()
    buyer.post(f"/lots/{lot['id']}/contact")
    contact = seller.get("/contacts").json()["items"][0]
    seller.post(f"/contacts/{contact['id']}/answer", {"status": "accepted"})
    return lot


@pytest.fixture
def book(buyer, lot):
    def make(day=None, pay=True):
        data = {
            "site": "Hafenstr. 1, Duisburg",
            "visit_date": str(day or today()),
            "scope": "Check the grade",
        }
        response = buyer.post(f"/lots/{lot['id']}/bookings", data)
        assert response.status_code == 201, response.text
        booking = f"/bookings/{response.json()['id']}"
        if pay:
            assert buyer.post(f"{booking}/payment", {"outcome": "success"}).status_code == 200
        return booking

    return make


@pytest.fixture
def accepted(admin, inspector, book):
    """A paid booking the inspector has accepted."""
    booking = book()
    person = admin.get(f"{booking}/inspectors").json()[0]["id"]
    assert admin.post(f"{booking}/assign", {"inspector_id": person}).status_code == 200
    assert inspector.post(f"{booking}/answer", {"status": "accepted"}).status_code == 200
    return booking
