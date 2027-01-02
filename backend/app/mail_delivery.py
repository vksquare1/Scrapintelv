"""Opt-in pilot-only SMTP or Resend HTTPS delivery from the transactional queue.

No background delivery starts in demo, local outbox, tests or blocked production.
Claim a row in a short database transaction, release before network work, then update
the durable result. Resend retries reuse an idempotency key; SMTP is at-least-once.
The stored delivered state means transport accepted the send, not inbox receipt.
"""

import json
import logging
import re
import smtplib
import ssl
from dataclasses import dataclass
from datetime import timedelta
from email.message import EmailMessage
from threading import Event
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from sqlalchemy import and_, or_, select

from .config import Settings
from .db import Database, now
from .models import EmailToken, OutboxEmail
from .security import digest

log = logging.getLogger("scrapintel.mail")
MAX_ATTEMPTS = 5
LEASE = timedelta(minutes=5)
REMOVED_BODY = "[Delivery message body removed]"


@dataclass(frozen=True)
class Delivery:
    id: str
    recipient: str
    subject: str
    body: str
    attempt: int


def _pilot_only(settings: Settings) -> None:
    if settings.env != "pilot" or settings.mail_mode not in ("smtp", "resend") or not settings.pilot_approved:
        raise RuntimeError("Mail delivery is restricted to the approved pilot")


def smtp_send(settings: Settings, delivery: Delivery) -> None:
    _pilot_only(settings)
    if settings.mail_mode != "smtp":
        raise RuntimeError("SMTP is not configured")
    if delivery.recipient.lower() not in settings.pilot_allowed_emails:
        raise RuntimeError("Recipient outside approved pilot")
    message = EmailMessage()
    message["From"] = settings.smtp_from
    message["To"] = delivery.recipient
    message["Subject"] = delivery.subject
    message["Message-ID"] = f"<{delivery.id}@{settings.smtp_from.split('@')[-1]}>"
    message.set_content(delivery.body)
    context = ssl.create_default_context()

    def transmit(client):
        client.login(settings.smtp_username, settings.smtp_password.get_secret_value())
        if client.send_message(message):
            raise RuntimeError("SMTP rejected recipient")

    if settings.smtp_port == 465:
        with smtplib.SMTP_SSL(settings.smtp_host, 465, timeout=10, context=context) as client:
            transmit(client)
    else:
        with smtplib.SMTP(settings.smtp_host, 587, timeout=10) as client:
            client.ehlo()
            client.starttls(context=context)  # No plaintext fallback.
            client.ehlo()
            transmit(client)


class PermanentDeliveryError(RuntimeError):
    """Provider rejected the request; repeating it will not fix the problem."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None  # Never forward authorization to a different host.


def resend_send(settings: Settings, delivery: Delivery) -> None:
    _pilot_only(settings)
    if settings.mail_mode != "resend" or not settings.resend_api_key:
        raise RuntimeError("Resend is not configured")
    if delivery.recipient.lower() not in settings.pilot_allowed_emails:
        raise PermanentDeliveryError("Recipient outside approved pilot")
    payload = json.dumps(
        {
            "from": settings.resend_from,
            "to": [delivery.recipient],
            "subject": delivery.subject,
            "text": delivery.body,
        }
    ).encode()
    request = Request(
        "https://api.resend.com/emails",
        data=payload,
        method="POST",
        headers={
            "Authorization": "Bearer " + settings.resend_api_key.get_secret_value(),
            "Content-Type": "application/json",
            "Idempotency-Key": "scrapintel-outbox-" + delivery.id,
            "User-Agent": "ScrapIntel/16",
        },
    )
    try:
        with build_opener(NoRedirect()).open(request, timeout=10) as response:
            result = json.loads(response.read(16384))
            if not isinstance(result, dict) or not isinstance(result.get("id"), str) or not result["id"]:
                raise RuntimeError("Provider did not acknowledge send")
    except HTTPError as exc:
        # Never persist provider response: it may contain a mailbox or other private data.
        if 400 <= exc.code < 500 and exc.code != 429:
            raise PermanentDeliveryError("Provider rejected send") from None
        raise RuntimeError("Provider unavailable") from None


def configured_send(settings: Settings, delivery: Delivery) -> None:
    if settings.mail_mode == "resend":
        resend_send(settings, delivery)
    else:
        smtp_send(settings, delivery)


def _finish(row: OutboxEmail, state: str, reason: str | None = None) -> None:
    row.delivery_state, row.last_error = state, reason
    row.lease_until, row.next_attempt_at = None, None
    row.body = REMOVED_BODY
    if state == "delivered":
        row.delivered_at = now()


def _claim(database: Database, settings: Settings) -> tuple[bool, Delivery | None]:
    timestamp = now()
    with database.writer() as db:
        row = db.scalar(
            select(OutboxEmail)
            .where(
                or_(
                    and_(
                        OutboxEmail.delivery_state == "pending",
                        or_(
                            OutboxEmail.next_attempt_at.is_(None),
                            OutboxEmail.next_attempt_at <= timestamp,
                        ),
                    ),
                    and_(OutboxEmail.delivery_state == "sending", OutboxEmail.lease_until <= timestamp),
                )
            )
            .order_by(OutboxEmail.created_at, OutboxEmail.id)
            .limit(1)
        )
        if not row:
            return False, None
        # Never route a fixture or unapproved mailbox to the external provider.
        if row.recipient.lower() not in settings.pilot_allowed_emails:
            _finish(row, "suppressed", "unapproved_recipient")
        elif row.delivery_attempts >= MAX_ATTEMPTS:
            _finish(row, "failed", "attempts_exhausted")
        elif (
            settings.mail_mode == "resend"
            and row.delivery_attempts
            and (timestamp - row.created_at >= timedelta(hours=23))
        ):
            # Never retry an uncertain accepted request after the provider's idempotency window.
            _finish(row, "failed", "resend_retry_window_expired")
        else:
            # A resend revokes an earlier link. Skip invalid/expired links instead of
            # sending an old registration message after its newer replacement.
            link = re.search(r"#token=(\S+)", row.body)
            if link:
                token = db.get(EmailToken, digest(link.group(1)))
                if not token or token.expires_at <= timestamp:
                    _finish(row, "suppressed", "invalidated_link")
                    db.commit()
                    return True, None
            row.delivery_state = "sending"
            row.delivery_attempts += 1
            row.lease_until = timestamp + LEASE
            delivery = Delivery(row.id, row.recipient, row.subject, row.body, row.delivery_attempts)
            db.commit()
            return True, delivery
        db.commit()
        return True, None


def deliver_one(database: Database, settings: Settings, send=configured_send) -> bool:
    _pilot_only(settings)
    worked, delivery = _claim(database, settings)
    if not delivery:
        return worked
    error = None
    permanent = False
    try:
        send(settings, delivery)
    except PermanentDeliveryError:
        error, permanent = "resend_rejected", True
    except Exception:
        # SMTP exceptions may contain credentials, envelope addresses or message body.
        error = f"{settings.mail_mode}_delivery_failed"
        log.warning("Pilot mail delivery failed; retry policy will apply")
    with database.writer() as db:
        row = db.get(OutboxEmail, delivery.id)
        # The original claim must still be valid. A long-idle or crashed worker can
        # never finish another worker's newer claim.
        if not row or row.delivery_state != "sending" or row.delivery_attempts != delivery.attempt:
            return True
        if not error:
            _finish(row, "delivered")
        elif permanent or row.delivery_attempts >= MAX_ATTEMPTS:
            _finish(row, "failed", error)
        else:
            row.delivery_state, row.last_error, row.lease_until = "pending", error, None
            row.next_attempt_at = now() + timedelta(seconds=30 * 4 ** (row.delivery_attempts - 1))
        db.commit()
    return True


def run_worker(database: Database, settings: Settings, stop: Event) -> None:
    _pilot_only(settings)
    while not stop.is_set():
        try:
            worked = deliver_one(database, settings)
        except Exception:
            log.warning("Pilot mail worker unavailable; it will retry")
            worked = False
        stop.wait(1 if worked else 5)
