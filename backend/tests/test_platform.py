import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from conftest import ORIGIN
from fastapi import Depends
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings
from app.db import Base
from app.deps import approved

PUBLIC = {
    "/api/health", "/api/auth/register", "/api/auth/resend-verification", "/api/auth/verify-email",
    "/api/auth/login", "/api/auth/session", "/api/auth/forgot-password", "/api/auth/reset-password",
    "/api/dev/outbox", "/api/catalogue",
    "/api/public/lots", "/api/public/lots/{lot_id}", "/api/public/lots/{lot_id}/photo",
    "/api/public/requirements", "/api/public/trade",
}  # fmt: skip


def api_routes(portal):
    """Every (method, path) in the API, taken from the generated schema."""
    schema = portal.app.openapi()["paths"]
    return [(m.upper(), p) for p, methods in schema.items() if p.startswith("/api/") for m in methods]


def test_every_other_endpoint_requires_sign_in(portal):
    private = [(m, p) for m, p in api_routes(portal) if p not in PUBLIC]
    assert len(private) >= 20
    for method, path in private:
        body = None if path == "/api/photos" else {}  # Photos are not sent as JSON.
        response = portal.browser().call(method, path.removeprefix("/api"), body)
        assert response.status_code == 401, path


def test_admin_endpoints_refuse_members(portal):
    member = portal.browser().join()
    admin_routes = [(m, p) for m, p in api_routes(portal) if p.startswith("/api/admin/")]
    assert len(admin_routes) >= 2
    for method, path in admin_routes:
        response = member.call(method, path.removeprefix("/api"), {"status": "approved"})
        assert response.status_code == 403, path


def test_business_guard_requires_approval_and_role(portal, admin):
    @portal.app.get("/api/trade", dependencies=[Depends(approved("buyer"))])
    def trade():
        return {}

    # Added after the catch-all page route, so move it in front.
    portal.app.router.routes.insert(0, portal.app.router.routes.pop())
    buyer = portal.browser().join()
    assert buyer.get("/trade").json()["error"] == "approvalRequired"
    for row in admin.get("/admin/applications").json()["items"]:
        admin.post(f"/admin/applications/{row['id']}/decision", {"status": "approved"})
    assert buyer.get("/trade").status_code == 200
    seller = portal.browser().join("seller@example.com", role="seller")
    assert seller.get("/trade").json()["error"] == "forbidden"


def test_csrf_origin_host_and_body_checks(portal):
    member = portal.browser().join()
    change = {"name": "Asha", "phone": "+91 20 5555 0101"}
    good, member.csrf = member.csrf, ""
    assert member.call("PATCH", "/account/profile", change).json()["error"] == "sessionChanged"
    member.csrf = good
    assert member.call("PATCH", "/account/profile", change, Origin="https://evil.example").status_code == 403
    assert member.call("PATCH", "/account/profile", change).status_code == 200
    raw = portal.browser().http
    assert raw.get("/api/health", headers={"Host": "evil.example"}).status_code == 400
    login = {"email": "a@example.com", "password": "x"}
    assert raw.post("/api/auth/login", data=login).status_code == 415
    assert raw.post("/api/auth/login", content=b"x" * 1_000_001).status_code == 413
    broken = raw.post("/api/auth/login", content=b"{", headers={"Content-Type": "application/json"})
    assert broken.status_code == 422


def test_rate_limits(make_portal):
    portal = make_portal(rate_limits=True)
    browser = portal.browser()
    codes = [browser.post("/auth/forgot-password", {"email": "a@example.com"}).status_code for _ in range(6)]
    assert codes == [202] * 5 + [429]
    codes = [browser.login(f"user{n}@example.com").status_code for n in range(31)]
    assert codes == [401] * 30 + [429]


def test_unexpected_errors_hide_details(portal):
    portal.database.reader = None
    response = portal.browser().get("/health")
    assert (response.status_code, response.json()) == (500, {"error": "serverError"})


def test_unknown_paths_and_headers(portal):
    browser = portal.browser()
    assert browser.get("/nothing").json() == {"error": "notFound"}
    response = browser.get("/health")
    assert response.headers["cache-control"] == "no-store"
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
    for path in (
        "/assets/../backend/app/main.py",
        "/assets/%2e%2e/package.json",
        "/react/%2e%2e/package.json",
    ):
        reply = TestClient(portal.app, base_url=ORIGIN).get(path)
        assert "scrapintel-v15" not in reply.text and "FastAPI" not in reply.text


def test_models_match_migrations(portal):
    with portal.database.engine.connect() as connection:
        assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []


def test_unsafe_configurations_refuse_to_start():
    for options in ({"env": "production"}, {"host": "0.0.0.0"}):
        with pytest.raises(ValidationError):
            Settings(_env_file=None, **options)
