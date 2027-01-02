"""Resend pilot transport tests; no credentials or external network."""

import json
from unittest.mock import MagicMock
from urllib.error import HTTPError

import pytest
from pydantic import ValidationError
from test_email_pilot import INVITES, settings_for

from app import mail_delivery
from app.config import Settings


def config(tmp_path, **overrides):
    options = dict(
        mail_mode="resend",
        smtp_host="",
        smtp_username="",
        smtp_password=None,
        smtp_from="",
        resend_from="onboarding@resend.dev",
        resend_api_key="re_fake_test",
    )
    return settings_for(tmp_path, **(options | overrides))


def test_resend_request_payload_and_stable_idempotency(tmp_path, monkeypatch):
    s = config(tmp_path)
    opener = MagicMock()
    opener.open.return_value.__enter__.return_value.read.return_value = b'{"id":"test-message"}'
    monkeypatch.setattr(mail_delivery, "build_opener", lambda *_: opener)
    for attempt in (1, 2):
        mail_delivery.configured_send(
            s, mail_delivery.Delivery("fixture-id", INVITES[0], "Verify", "Test", attempt)
        )
    assert opener.open.call_count == 2
    for call in opener.open.call_args_list:
        req = call.args[0]
        assert req.full_url == "https://api.resend.com/emails"
        assert req.get_header("Authorization") == "Bearer re_fake_test"
        assert req.get_header("Idempotency-key") == "scrapintel-outbox-fixture-id"
        assert call.kwargs["timeout"] == 10
        assert json.loads(req.data) == {
            "from": "onboarding@resend.dev",
            "to": [INVITES[0]],
            "subject": "Verify",
            "text": "Test",
        }


@pytest.mark.parametrize("code", [400, 401, 403, 422, 429, 503])
def test_resend_response_errors_redacted(tmp_path, monkeypatch, code):
    opener = MagicMock()
    opener.open.side_effect = HTTPError("https://api.resend.com/emails", code, "SECRET", {}, None)
    monkeypatch.setattr(mail_delivery, "build_opener", lambda *_: opener)
    expected = mail_delivery.PermanentDeliveryError if code < 500 and code != 429 else RuntimeError
    with pytest.raises(expected) as exc:
        mail_delivery.resend_send(config(tmp_path), mail_delivery.Delivery("x", INVITES[0], "Test", "x", 1))
    assert "SECRET" not in str(exc.value)


def test_uninvited_no_transport(tmp_path, monkeypatch):
    monkeypatch.setattr(mail_delivery, "build_opener", lambda *_: pytest.fail("unexpected network"))
    with pytest.raises(mail_delivery.PermanentDeliveryError):
        mail_delivery.resend_send(
            config(tmp_path), mail_delivery.Delivery("x", "stranger@example.com", "x", "x", 1)
        )


@pytest.mark.parametrize(
    "changes",
    [
        {"pilot_approved": False},
        {"resend_api_key": None},
        {"resend_from": "invalid"},
        {"smtp_username": "conflicting"},
        {"pilot_allowed_emails": []},
    ],
)
def test_invalid_pilot_config(tmp_path, changes):
    with pytest.raises(ValidationError):
        config(tmp_path, **changes)


def test_never_enable_resend_in_demo():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, env="demo", mail_mode="resend", resend_api_key="re_fake")
