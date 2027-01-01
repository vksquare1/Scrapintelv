import hmac
from datetime import timedelta
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import update
from sqlalchemy.orm import Session

from . import accounts
from .config import Settings
from .db import get_db, now
from .errors import AppError
from .models import AuditEntry, User, UserSession
from .security import csrf_token, digest

COOKIE = "scrapintel_session"

Db = Annotated[Session, Depends(get_db)]


def app_settings(request: Request) -> Settings:
    return request.app.state.settings


Config = Annotated[Settings, Depends(app_settings)]


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


Ip = Annotated[str, Depends(client_ip)]


def optional_user(request: Request, db: Db, settings: Config) -> User | None:
    token = request.cookies.get(COOKIE)
    found = accounts.session_user(db, settings, token) if token else None
    if not found:
        return None
    user, record = found
    if settings.env == "pilot" and user.email not in settings.pilot_allowed_emails:
        return None  # An invite removed by the operator revokes access immediately.
    if request.method not in ("GET", "HEAD"):
        sent = request.headers.get("x-csrf-token", "")
        if not hmac.compare_digest(sent.encode(), csrf_token(token).encode()):
            raise AppError(403, "sessionChanged")
    if record.last_seen_at < now() - timedelta(minutes=5):
        # Its own transaction, so it is kept even when the request itself fails or only reads.
        db.rollback()
        with request.app.state.database.writer() as writer:
            writer.execute(
                update(UserSession).where(UserSession.token_hash == digest(token)).values(last_seen_at=now())
            )
            writer.commit()
        found = accounts.session_user(db, settings, token)
        return found[0] if found else None
    return user


def current_user(user: Annotated[User | None, Depends(optional_user)]) -> User:
    if not user:
        raise AppError(401, "signInRequired")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def approved(*roles: str):
    """Guard for business endpoints: signed in, approved by an administrator, and in one of these roles."""

    def guard(user: CurrentUser) -> User:
        if user.role not in roles:
            raise AppError(403, "forbidden")
        if user.approval != "approved":
            raise AppError(403, "approvalRequired")
        return user

    return guard


Admin = Annotated[User, Depends(approved("admin"))]


def limit(name: str, count: int, seconds: int):
    def guard(request: Request, settings: Config, ip: Ip) -> None:
        if settings.rate_limits:
            request.app.state.limiter.check(f"{name}|{ip}", count, seconds)

    return Depends(guard)


def closed_in_demo(settings: Config) -> None:
    """The demo is public and sends no emails: nobody may leave personal data or lock out other guests."""
    if settings.env == "demo":
        raise AppError(403, "demoClosed")


def log_download(request: Request, user: User, action: str, **data) -> None:
    """Downloads only read, so the note that one happened needs its own transaction."""
    with request.app.state.database.writer() as writer:
        writer.add(AuditEntry(actor_id=user.id, action=action, target_id=user.id, data=data or None))
        writer.commit()
