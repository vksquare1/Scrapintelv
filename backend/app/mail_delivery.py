"""Opt-in pilot-only SMTP delivery from the existing transactional queue.

No background delivery starts in demo, local outbox, tests or blocked production.
Claim a row in a short database transaction, release before network work, then update
the durable result. Retries reuse a Message-ID; SMTP itself is at-least-once, not exactly-once.
"""

import logging
import re
import smtplib
import ssl
from dataclasses import dataclass
from datetime import timedelta
from email.message import EmailMessage
from threading import Event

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
    if settings.env != "pilot" or settings.mail_mode != "smtp" or not settings.pilot_approved:
        raise RuntimeError("SMTP delivery is restricted to the approved pilot")


def smtp_send(settings: Settings, delivery: Delivery) -> None:
    _pilot_only(settings)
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


def deliver_one(database: Database, settings: Settings, send=smtp_send) -> bool:
    _pilot_only(settings)
    worked, delivery = _claim(database, settings)
    if not delivery:
        return worked
    error = None
    try:
        send(settings, delivery)
    except Exception:
        # SMTP exceptions may contain credentials, envelope addresses or message body.
        error = "smtp_delivery_failed"
        log.warning("Pilot mail delivery failed; retry policy will apply")
    with database.writer() as db:
        row = db.get(OutboxEmail, delivery.id)
        # The original claim must still be valid. A long-idle or crashed worker can
        # never finish another worker's newer claim.
        if not row or row.delivery_state != "sending" or row.delivery_attempts != delivery.attempt:
            return True
        if not error:
            _finish(row, "delivered")
        elif row.delivery_attempts >= MAX_ATTEMPTS:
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
