"""Full account lifecycle against the actual Resend adapter with a fake HTTPS provider."""

import json
import re
from unittest.mock import MagicMock

import pytest
from conftest import PASSWORD, Portal
from test_email_pilot import INVITES, SITE, browser
from test_resend_adapter import config

from app import cli, mail_delivery, security
from app.db import Database
from app.main import create_app


@pytest.mark.parametrize("role", ["buyer", "seller", "inspector"])
def test_resend_account_lifecycle(tmp_path, monkeypatch, role):
    settings = config(tmp_path)
    cli.migrate(settings)
    database = Database(settings.database_url)
    with database.writer() as db:
        cli._add_user(db, "admin", "Test Operations", "Duisburg", INVITES[-1], security.hasher.hash(PASSWORD))
        db.commit()
    database.engine.dispose()
    portal = Portal(create_app(settings))
    opener = MagicMock()
    opener.open.return_value.__enter__.return_value.read.return_value = b'{"id":"fictional-mail"}'
    monkeypatch.setattr(mail_delivery, "build_opener", lambda *_: opener)
    email = f"{role}@example.com"
    member = browser(portal)
    admin = browser(portal)

    def drain():
        for _ in range(20):
            if not mail_delivery.deliver_one(portal.database, settings):
                break
        else:
            pytest.fail("Outbox did not drain")
        return [json.loads(c.args[0].data) for c in opener.open.call_args_list]

    def token_for(path):
        for message in reversed(drain()):
            if message["to"] == [email] and (
                link := re.search(SITE + path + r"#token=(\S+)", message["text"])
            ):
                return link.group(1)
        pytest.fail("Missing expected provider payload")

    try:
        health = member.get("/health").json()
        assert health["registration_policy"] == "invitation-only"
        assert health["payment_mode"] == "simulated"
        assert member.register(email, role=role).status_code == 202
        assert member.login(email).status_code == 403
        verify = token_for("/verify-email")
        assert member.post("/auth/verify-email", {"token": verify, "password": PASSWORD}).status_code == 200
        assert member.post("/auth/verify-email", {"token": verify, "password": PASSWORD}).status_code == 400
        response = member.login(email)
        assert response.status_code == 200
        assert all(flag in response.headers["set-cookie"] for flag in ("HttpOnly", "Secure", "SameSite=lax"))
        assert response.json()["user"]["role"] == role
        assert response.json()["user"]["approval"] == "pending"
        assert admin.login(INVITES[-1]).status_code == 200
        application = admin.get("/admin/applications").json()["items"][0]
        assert (
            admin.post(
                f"/admin/applications/{application['id']}/decision", {"status": "approved"}
            ).status_code
            == 200
        )
        assert member.get("/auth/session").json()["user"]["approval"] == "approved"
        assert member.get("/admin/applications").status_code == 403
        assert member.get("/dev/outbox").status_code == 404
        assert browser(portal).post("/auth/forgot-password", {"email": email}).status_code == 202
        reset = token_for("/reset-password")
        other = browser(portal)
        assert other.login(email).status_code == 200
        new_password = "Second-Example-Passphrase-5"
        assert (
            browser(portal)
            .post("/auth/reset-password", {"token": reset, "password": new_password})
            .status_code
            == 200
        )
        assert member.get("/auth/session").json()["user"] is None
        assert other.get("/auth/session").json()["user"] is None
        assert (
            browser(portal)
            .post("/auth/reset-password", {"token": reset, "password": new_password})
            .status_code
            == 400
        )
        assert member.login(email).status_code == 401
        assert member.login(email, new_password).status_code == 200
        logout = member.post("/auth/logout")
        assert logout.status_code == 200
        assert all(flag in logout.headers["set-cookie"] for flag in ("HttpOnly", "Secure", "Max-Age=0"))
        assert member.get("/auth/session").json()["user"] is None
        drain()
        assert all("#token=" not in row.body for row in portal.emails(email))
    finally:
        portal.database.engine.dispose()
