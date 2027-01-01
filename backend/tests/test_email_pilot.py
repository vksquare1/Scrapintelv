"""Invitation-only SMTP pilot tests. All email delivery is injected/mocked; no external calls."""

import re
import ssl
from datetime import timedelta
from unittest.mock import MagicMock

import pytest
from conftest import PASSWORD, Portal
from pydantic import ValidationError

from app import cli, mail_delivery, security
from app.config import Settings
from app.db import Database, now
from app.main import create_app
from app.models import OutboxEmail

SITE = "https://pilot.example"
INVITES = ["buyer@example.com", "seller@example.com", "inspector@example.com", "admin@example.com"]


def settings_for(tmp_path, **changes):
    options = dict(
        env="pilot",
        pilot_approved=True,
        pilot_allowed_emails=INVITES,
        public_url=SITE,
        database_path=tmp_path / "pilot.db",
        mail_mode="smtp",
        smtp_host="smtp.example",
        smtp_port=587,
        smtp_username="test-only",
        smtp_password="fictional-secret",
        smtp_from="sender@example.com",
    )
    return Settings(_env_file=None, **(options | changes))


@pytest.fixture
def pilot(tmp_path):
    settings = settings_for(tmp_path)
    cli.migrate(settings)
    database = Database(settings.database_url)
    with database.writer() as db:
        cli._add_user(db, "admin", "Pilot Admin", "Duisburg", INVITES[-1], security.hasher.hash(PASSWORD))
        db.commit()
    database.engine.dispose()
    portal = Portal(create_app(settings))
    yield portal, settings
    portal.database.engine.dispose()


def browser(portal):
    user = portal.browser()
    user.origin = SITE
    user.http.base_url = SITE
    return user


def row_for(portal, item):
    with portal.database.reader() as db:
        return db.get(OutboxEmail, item)


@pytest.mark.parametrize(
    "role, country",
    [
        ("buyer", "India"),
        ("seller", "Germany"),
        ("inspector", "Germany"),
    ],
)
def test_invited_register_deliver_verify_sign_in_and_admin_review(pilot, role, country):
    portal, settings = pilot
    member, admin = browser(portal), browser(portal)
    email = f"{role}@example.com"
    assert member.get("/health").json()["registration_open"]
    assert member.get("/health").json()["mail_mode"] == "smtp"
    assert member.get("/dev/outbox").status_code == 404
    assert member.register(email, role=role).status_code == 202
    assert member.login(email).json()["error"] == "emailNotVerified"
    messages = []
    assert mail_delivery.deliver_one(portal.database, settings, lambda _s, msg: messages.append(msg))
    assert len(messages) == 1
    message = messages[0]
    assert message.recipient == email
    assert SITE + "/verify-email#token=" in message.body
    token = re.search(r"#token=(\S+)", message.body).group(1)
    delivered = row_for(portal, message.id)
    assert delivered.delivery_state == "delivered"
    assert delivered.delivered_at and delivered.delivery_attempts == 1
    assert token not in delivered.body
    verified = member.post("/auth/verify-email", {"token": token, "password": PASSWORD})
    assert verified.status_code == 200
    assert member.post("/auth/verify-email", {"token": token, "password": PASSWORD}).status_code == 400
    login = member.login(email)
    assert login.status_code == 200
    assert "Secure" in login.headers["set-cookie"]
    user = login.json()["user"]
    assert (user["role"], user["country"], user["approval"]) == (role, country, "pending")
    assert member.get("/admin/applications").status_code == 403
    assert admin.login(INVITES[-1]).status_code == 200
    item = admin.get("/admin/applications").json()["items"][0]
    assert admin.post(f"/admin/applications/{item['id']}/decision", {"status": "approved"}).status_code == 200
    assert member.get("/auth/session").json()["user"]["approval"] == "approved"
    assert member.post("/auth/logout").status_code == 200
    assert member.get("/auth/session").json()["user"] is None


def test_noninvited_address_and_self_assigned_admin_are_refused(pilot):
    portal, settings = pilot
    member = browser(portal)
    refused = member.register("stranger@example.com")
    assert (refused.status_code, refused.json()["error"]) == (403, "pilotInviteRequired")
    assert member.register(INVITES[0], role="admin").status_code == 422
    assert not mail_delivery.deliver_one(portal.database, settings, lambda *_: pytest.fail("No delivery"))
    assert member.post("/auth/forgot-password", {"email": "stranger@example.com"}).status_code == 403
    assert member.login("stranger@example.com").status_code == 401
    assert member.get("/dev/outbox").status_code == 404


def test_resends_suppress_invalid_old_tokens_and_retries_redact_failures(pilot):
    portal, settings = pilot
    user = browser(portal)
    assert user.register(INVITES[0]).status_code == 202
    old = portal.emails(INVITES[0])[-1]
    assert user.post("/auth/resend-verification", {"email": INVITES[0]}).status_code == 202
    new = portal.emails(INVITES[0])[-1]
    # Old token superseded: only the new message is eligible for actual delivery.
    assert mail_delivery.deliver_one(portal.database, settings, lambda *_: pytest.fail("Expired link sent"))
    assert row_for(portal, old.id).delivery_state == "suppressed"

    def fail(_settings, _delivery):
        raise RuntimeError("Private provider response: fictional-secret buyer@example.com")

    assert mail_delivery.deliver_one(portal.database, settings, fail)
    pending = row_for(portal, new.id)
    assert pending.delivery_state == "pending"
    assert pending.last_error == "smtp_delivery_failed"
    assert pending.delivery_attempts == 1 and pending.next_attempt_at > now()
    assert not mail_delivery.deliver_one(portal.database, settings, fail)
    with portal.database.writer() as db:
        item = db.get(OutboxEmail, new.id)
        item.next_attempt_at = now() - timedelta(seconds=1)
        db.commit()
    messages = []
    assert mail_delivery.deliver_one(portal.database, settings, lambda _s, msg: messages.append(msg))
    assert messages[0].id == new.id and messages[0].attempt == 2
    assert row_for(portal, new.id).delivery_state == "delivered"


def test_noninvite_suppressed_without_transport_even_for_legacy_rows(pilot):
    portal, settings = pilot
    with portal.database.writer() as db:
        row = OutboxEmail(recipient="fixture@example.com", subject="Example", body="Sample")
        db.add(row)
        db.commit()
        item = row.id
    assert mail_delivery.deliver_one(portal.database, settings, lambda *_: pytest.fail("Unexpected send"))
    assert row_for(portal, item).delivery_state == "suppressed"
    assert row_for(portal, item).body == mail_delivery.REMOVED_BODY


def test_removing_invite_revokes_existing_session(pilot):
    portal, settings = pilot
    admin = browser(portal)
    assert admin.login(INVITES[-1]).status_code == 200
    settings.pilot_allowed_emails = INVITES[:-1]
    assert admin.get("/auth/session").json()["user"] is None
    assert admin.login(INVITES[-1]).status_code == 401


@pytest.mark.parametrize(
    "changes",
    [
        {"pilot_approved": False},
        {"pilot_allowed_emails": []},
        {"pilot_allowed_emails": ["no address"]},
        {"mail_mode": "outbox"},
        {"smtp_password": None},
        {"smtp_from": "bad\r\naddress@example.com"},
        {"public_url": "https://scrapintel-nexora-demo.vercel.app"},
        {"public_url": "https://pilot.example/path"},
        {"rate_limits": False},
        {"demo_password": "fixture-password"},
        {"env": "demo"},
        {"env": "production"},
    ],
)
def test_pilot_cannot_start_without_separate_approved_safe_config(tmp_path, changes):
    with pytest.raises(ValidationError):
        settings_for(tmp_path, **changes)


def test_pilot_never_seeds_fixture_users(tmp_path):
    with pytest.raises(SystemExit):
        cli.seed_demo(settings_for(tmp_path))


@pytest.mark.parametrize("port", [465, 587])
def test_smtp_uses_verified_tls_and_authenticated_transport(tmp_path, monkeypatch, port):
    settings = settings_for(tmp_path, smtp_port=port)
    client = MagicMock()
    client.send_message.return_value = {}
    connection = MagicMock()
    connection.return_value.__enter__.return_value = client
    name = "SMTP_SSL" if port == 465 else "SMTP"
    monkeypatch.setattr(mail_delivery.smtplib, name, connection)
    message = mail_delivery.Delivery("message-id", INVITES[0], "Verification", "Test message", 1)
    mail_delivery.smtp_send(settings, message)
    client.login.assert_called_once_with("test-only", "fictional-secret")
    sent = client.send_message.call_args.args[0]
    assert str(sent["To"]) == INVITES[0] and str(sent["Message-ID"]) == "<message-id@example.com>"
    if port == 587:
        assert [c[0] for c in client.mock_calls][:4] == ["ehlo", "starttls", "ehlo", "login"]
        context = client.starttls.call_args.kwargs["context"]
    else:
        context = connection.call_args.kwargs["context"]
    assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname


def test_unapproved_mode_cannot_call_smtp_worker(tmp_path):
    settings = Settings(_env_file=None, database_path=tmp_path / "fixture.db")
    with pytest.raises(RuntimeError):
        mail_delivery.deliver_one(None, settings)  # Guard must run before DB/network access.
