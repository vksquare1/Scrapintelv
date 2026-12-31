import hashlib
import hmac
import secrets
import threading
import time
from collections import deque

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from .errors import AppError

hasher = PasswordHasher()
# Verified when the email is unknown, so that response takes as long as a wrong password.
DUMMY_HASH = hasher.hash(secrets.token_urlsafe(16))

COMMON_PASSWORDS = {
    "1234567890", "12345678910", "0123456789", "1111111111", "0000000000", "password12", "password123",
    "password1234", "qwertyuiop", "qwerty12345", "qwerty1234", "1q2w3e4r5t", "iloveyou12", "welcome123",
    "welcome1234", "admin12345", "administrator", "letmein123", "changeme123", "scrapintel", "scrapintel1",
    "scrapintel123",
}  # fmt: skip


def password_ok(password: str, email: str = "") -> bool:
    lowered = password.lower()
    local_part = email.split("@")[0].lower()
    return (
        10 <= len(password) <= 128
        and lowered not in COMMON_PASSWORDS
        and len(set(lowered)) >= 4
        and not (len(local_part) >= 4 and local_part in lowered)
    )


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return hasher.verify(password_hash, password)
    except VerificationError, InvalidHashError:
        return False


def password_ok_for(db, user, password: str) -> None:
    """Asks for the password again before something that can't be undone. Ends the open transaction."""
    password_hash = user.password_hash
    db.rollback()  # Release the write lock while hashing.
    if not verify_password(password_hash, password):
        raise AppError(422, "checkFields", {"password": "wrongPassword"})


def new_token() -> str:
    return secrets.token_urlsafe(32)


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def csrf_token(session_token: str) -> str:
    """Derived from the HttpOnly cookie, so a page on another site can't obtain it."""
    return hmac.new(session_token.encode(), b"csrf", hashlib.sha256).hexdigest()


class RateLimiter:
    """Sliding window kept in memory. Correct for one process, which is how the local server runs."""

    def __init__(self):
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def check(self, key: str, limit: int, seconds: int) -> None:
        moment = time.monotonic()
        with self._lock:
            if len(self._hits) > 10_000:
                self._hits = {k: v for k, v in self._hits.items() if v and v[-1] > moment - 3600}
            hits = self._hits.setdefault(key, deque())
            while hits and hits[0] <= moment - seconds:
                hits.popleft()
            if len(hits) >= limit:
                raise AppError(429, "rateLimit")
            hits.append(moment)
