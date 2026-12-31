"""The public demo: made-up data only, and nothing that hands a stranger an account."""

import pytest
from conftest import Portal
from pydantic import ValidationError

from app import cli
from app.config import Settings
from app.main import create_app

SITE = "https://demo.example"
OPTIONS = {
    "env": "demo", "host": "0.0.0.0", "public_url": SITE,
    "demo_password": "Traders-only-123456", "demo_admin_password": "Admin-only-12345678",
}  # fmt: skip


@pytest.fixture
def demo(tmp_path, monkeypatch):
    monkeypatch.setenv("RENDER_EXTERNAL_HOSTNAME", "backend.example")
    settings = Settings(_env_file=None, database_path=tmp_path / "demo.db", **OPTIONS)
    cli.migrate(settings)
    cli.seed_demo(settings)
    cli.seed_demo(settings)  # A restart that kept the disk.
    portal = Portal(create_app(settings))
    yield portal
    portal.database.engine.dispose()


def browser(demo):
    visitor = demo.browser()
    visitor.http.base_url = "https://backend.example"  # Vercel forwards with the backend's own host name.
    visitor.origin = SITE
    return visitor


def test_accounts_and_example_data(demo):
    buyer = browser(demo)
    login = buyer.login("buyer-a@demo.example.com", OPTIONS["demo_password"])
    assert login.status_code == 200 and "Secure" in login.headers["set-cookie"]
    assert buyer.get("/lots").json()["total"] == 3
    guest, admin = browser(demo), browser(demo)
    assert guest.login("admin@demo.example.com", OPTIONS["demo_password"]).status_code == 401
    assert admin.login("admin@demo.example.com", OPTIONS["demo_admin_password"]).status_code == 200


def test_only_administrators_read_the_outbox(demo):
    visitor, buyer, admin = browser(demo), browser(demo), browser(demo)
    buyer.login("buyer-a@demo.example.com", OPTIONS["demo_password"])
    admin.login("admin@demo.example.com", OPTIONS["demo_admin_password"])
    codes = [b.get("/dev/outbox").status_code for b in (visitor, buyer, admin)]
    assert codes == [401, 403, 200]
    health = visitor.get("/health").json()
    assert (health["environment"], health["outbox"]) == ("demo", False)


def test_nobody_can_register_or_change_a_password(demo):
    visitor, buyer = browser(demo), browser(demo)
    assert visitor.register("new@example.com").json()["error"] == "demoClosed"
    for path in ("resend-verification", "forgot-password"):
        refused = visitor.post(f"/auth/{path}", {"email": "admin@demo.example.com"})
        assert (refused.status_code, refused.json()["error"]) == (403, "demoClosed")
    assert demo.emails("admin@demo.example.com") == []
    buyer.login("buyer-a@demo.example.com", OPTIONS["demo_password"])
    change = {"current": OPTIONS["demo_password"], "password": "Another-Horse-8"}
    assert buyer.post("/auth/change-password", change).json()["error"] == "demoClosed"


def test_other_sites_and_hosts_are_refused(demo):
    visitor = browser(demo)
    login = {"email": "buyer-a@demo.example.com", "password": OPTIONS["demo_password"]}
    for origin in ("https://evil.example", "http://localhost:5173"):
        assert visitor.call("POST", "/auth/login", login, Origin=origin).status_code == 403
    assert visitor.http.get("/api/health", headers={"Host": "evil.example"}).status_code == 400


@pytest.mark.parametrize(
    "wrong",
    [
        {"public_url": "http://demo.example"},
        {"demo_password": ""},
        {"demo_admin_password": "short"},
        {"demo_admin_password": OPTIONS["demo_password"]},
    ],
)
def test_unsafe_demo_settings_are_refused(wrong):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **OPTIONS | wrong)
