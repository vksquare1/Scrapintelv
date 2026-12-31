"""Account rules: registration, sign-in, sessions, passwords and application review."""

from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from . import mailer, notices
from .config import Settings
from .db import now
from .errors import AppError
from .models import (
    COUNTRY,
    Application,
    AuditEntry,
    EmailToken,
    LoginThrottle,
    Organisation,
    User,
    UserSession,
)
from .schemas import CompanyFields, RegisterInput
from .security import DUMMY_HASH, digest, hasher, new_token, password_ok, verify_password


def audit(db: Session, actor: User | None, action: str, target: str | None = None, **data) -> None:
    db.add(
        AuditEntry(actor_id=actor.id if actor else None, action=action, target_id=target, data=data or None)
    )


def find_user(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email))


def active_admins(db: Session) -> list[User]:
    query = select(User).where(User.role == "admin", User.status == "active")
    return list(db.scalars(query).unique())


def _issue_token(db: Session, user: User, purpose: str, lifetime: timedelta) -> str:
    """Only the newest link of each kind works."""
    db.execute(delete(EmailToken).where(EmailToken.user_id == user.id, EmailToken.purpose == purpose))
    token = new_token()
    db.add(
        EmailToken(token_hash=digest(token), user_id=user.id, purpose=purpose, expires_at=now() + lifetime)
    )
    return token


def _use_token(db: Session, token: str, purpose: str) -> User:
    record = db.get(EmailToken, digest(token))
    if not record or record.purpose != purpose or record.expires_at <= now():
        raise AppError(400, "invalidLink")
    user = db.get(User, record.user_id)
    db.delete(record)
    return user


def _send_verification(db: Session, settings: Settings, user: User) -> None:
    token = _issue_token(db, user, "verify", timedelta(hours=settings.verify_token_hours))
    mailer.verify_email(db, settings, user, token)


# --- Registration and email links -------------------------------------------------------------------


def register(db: Session, settings: Settings, data: RegisterInput) -> None:
    """Behaves the same for a known email, so registration can't be used to discover accounts."""
    password_hash = hasher.hash(data.password)
    existing = find_user(db, data.email)
    if existing:
        if existing.email_verified_at:
            mailer.already_registered(db, settings, existing)
        else:
            # Nobody has proved they own this address yet, so the newest registration counts.
            _replace_registration(existing, data, password_hash)
            _send_verification(db, settings, existing)
        db.commit()
        return
    organisation = Organisation(
        name=data.company, city=data.city, country=COUNTRY[data.role], registration=data.registration
    )
    user = User(
        organisation=organisation, email=data.email, password_hash=password_hash, role=data.role,
        name=data.name, phone=data.phone, application=Application(details=data.details),
    )  # fmt: skip
    db.add(user)
    db.flush()
    _send_verification(db, settings, user)
    audit(db, user, "account.registered", user.id, role=user.role)
    db.commit()


def _replace_registration(user: User, data: RegisterInput, password_hash: str) -> None:
    user.password_hash, user.role, user.name, user.phone = password_hash, data.role, data.name, data.phone
    company = user.organisation
    company.name, company.city, company.registration = data.company, data.city, data.registration
    company.country, user.application.details = COUNTRY[data.role], data.details


def resend_verification(db: Session, settings: Settings, email: str) -> None:
    user = find_user(db, email)
    if user and not user.email_verified_at:
        _send_verification(db, settings, user)
        db.commit()


def confirm_email(db: Session, token: str, password: str) -> None:
    """Also asks for the password. Otherwise someone could register a stranger's address, wait for the
    stranger to open the link, and then use that confirmed account with a password only they know."""
    password_hash = _use_token(db, token, "verify").password_hash
    db.rollback()  # The token is only consumed below. Release the write lock while hashing.
    if not verify_password(password_hash, password):
        raise AppError(422, "checkFields", {"password": "wrongPassword"})
    user = _use_token(db, token, "verify")
    if user.password_hash != password_hash:
        raise AppError(409, "stateConflict")
    if not user.email_verified_at:
        user.email_verified_at = now()
        # The review queue is ordered by this: an application only enters it once the email is confirmed.
        user.application.submitted_at = now()
        _tell_admins(db, user)
        audit(db, user, "account.email_verified", user.id)
    db.commit()


# --- Sign-in and sessions ---------------------------------------------------------------------------


def _throttles(db: Session, settings: Settings, email: str, ip: str) -> list[tuple[LoginThrottle, int]]:
    """Per email and address, plus a higher limit per email so rotating addresses doesn't help."""
    window = timedelta(minutes=settings.lock_minutes)
    result = []
    for key, limit in (
        (digest(f"{email}|{ip}"), settings.lock_after_failures),
        (digest(email), settings.lock_after_failures_any_ip),
    ):
        row = db.get(LoginThrottle, key)
        if row is None:
            row = LoginThrottle(key=key, failures=0, window_started_at=now())
        elif row.window_started_at <= now() - window and not (row.locked_until and row.locked_until > now()):
            row.failures, row.window_started_at, row.locked_until = 0, now(), None
        result.append((row, limit))
    return result


def _refuse_if_locked(throttles: list[tuple[LoginThrottle, int]]) -> None:
    if any(row.locked_until and row.locked_until > now() for row, _ in throttles):
        raise AppError(429, "tooManyAttempts")


def sign_in(db: Session, settings: Settings, email: str, password: str, ip: str) -> tuple[User, str]:
    _refuse_if_locked(_throttles(db, settings, email, ip))
    user = find_user(db, email)
    password_hash = user.password_hash if user else DUMMY_HASH
    db.rollback()  # Release the write lock while hashing.
    correct = verify_password(password_hash, password)
    upgraded = hasher.hash(password) if correct and hasher.check_needs_rehash(password_hash) else None

    throttles = _throttles(db, settings, email, ip)
    # Checked again: parallel guesses may have reached the limit while this one was hashing.
    _refuse_if_locked(throttles)
    user = find_user(db, email)
    # The hash must be the one just checked; the password may have been reset meanwhile.
    if not (correct and user and user.password_hash == password_hash):
        for row, limit in throttles:
            row.failures += 1
            if row.failures >= limit:
                row.locked_until = now() + timedelta(minutes=settings.lock_minutes)
                audit(db, None, "account.locked", user.id if user else None)
            db.add(row)
        db.commit()
        raise AppError(401, "wrongCredentials")

    if user.status == "suspended":
        raise AppError(403, "accountSuspended")
    if not user.email_verified_at:
        raise AppError(403, "emailNotVerified")
    if upgraded:
        user.password_hash = upgraded
    clear_throttles(db, email, ip)
    _remove_expired(db, settings)
    token = _start_session(db, settings, user)
    user.last_login_at = now()
    audit(db, user, "account.signed_in", user.id)
    db.commit()
    return user, token


def _remove_expired(db: Session, settings: Settings) -> None:
    db.execute(delete(UserSession).where(UserSession.expires_at <= now()))
    db.execute(delete(EmailToken).where(EmailToken.expires_at <= now()))
    # Twice the time, so a lock that started late in its window has ended as well.
    old = now() - timedelta(minutes=2 * settings.lock_minutes)
    db.execute(delete(LoginThrottle).where(LoginThrottle.window_started_at <= old))


def clear_throttles(db: Session, email: str, ip: str) -> None:
    db.execute(delete(LoginThrottle).where(LoginThrottle.key.in_([digest(email), digest(f"{email}|{ip}")])))


def _start_session(db: Session, settings: Settings, user: User) -> str:
    token = new_token()
    db.add(
        UserSession(
            token_hash=digest(token),
            user_id=user.id,
            expires_at=now() + timedelta(hours=settings.session_hours),
        )
    )
    return token


def session_user(db: Session, settings: Settings, token: str) -> tuple[User, UserSession] | None:
    record = db.get(UserSession, digest(token))
    idle_limit = now() - timedelta(minutes=settings.session_idle_minutes)
    if not record or record.expires_at <= now() or record.last_seen_at <= idle_limit:
        return None
    user = db.get(User, record.user_id)
    return (user, record) if user.status == "active" else None


def sign_out(db: Session, token: str) -> None:
    db.execute(delete(UserSession).where(UserSession.token_hash == digest(token)))
    db.commit()


# --- Passwords --------------------------------------------------------------------------------------


def request_reset(db: Session, settings: Settings, email: str) -> None:
    user = find_user(db, email)
    if user and user.status == "active":
        token = _issue_token(db, user, "reset", timedelta(minutes=settings.reset_token_minutes))
        mailer.reset_password(db, settings, user, token)
        db.commit()


def _set_password(db: Session, settings: Settings, user: User, password_hash: str) -> None:
    user.password_hash = password_hash
    db.execute(delete(UserSession).where(UserSession.user_id == user.id))
    db.execute(delete(EmailToken).where(EmailToken.user_id == user.id))
    mailer.password_changed(db, settings, user)


def reset_password(db: Session, settings: Settings, token: str, password: str, ip: str) -> None:
    user = _use_token(db, token, "reset")
    email = user.email
    db.rollback()  # The token is only consumed below, once the new password is accepted and hashed.
    if not password_ok(password, email):
        raise AppError(422, "checkFields", {"password": "weakPassword"})
    password_hash = hasher.hash(password)
    user = _use_token(db, token, "reset")
    _set_password(db, settings, user, password_hash)
    if not user.email_verified_at:  # Opening the link proves control of the mailbox.
        user.email_verified_at = now()
        if user.application:
            user.application.submitted_at = now()
            _tell_admins(db, user)
    clear_throttles(db, user.email, ip)
    audit(db, user, "account.password_reset", user.id)
    db.commit()


def change_password(db: Session, settings: Settings, user: User, current: str, password: str) -> str:
    """Signs out every session and returns a new one for this browser."""
    user_id, email, old_hash = user.id, user.email, user.password_hash
    db.rollback()
    if not verify_password(old_hash, current):
        raise AppError(422, "checkFields", {"current": "wrongPassword"})
    if not password_ok(password, email):
        raise AppError(422, "checkFields", {"password": "weakPassword"})
    password_hash = hasher.hash(password)
    user = db.get(User, user_id, populate_existing=True)
    if user.password_hash != old_hash or user.status != "active":
        raise AppError(409, "stateConflict")
    _set_password(db, settings, user, password_hash)
    token = _start_session(db, settings, user)
    audit(db, user, "account.password_changed", user.id)
    db.commit()
    return token


# --- Applications -----------------------------------------------------------------------------------


def _tell_admins(db: Session, applicant: User) -> None:
    for admin in active_admins(db):
        notices.add(db, admin, "applicationSubmitted", "/app/applications", applicant.organisation.name)


def resubmit(db: Session, user: User, data: CompanyFields) -> User:
    application = user.application
    if not application or application.status != "rejected":
        raise AppError(409, "stateConflict")
    organisation = user.organisation
    organisation.name, organisation.city = data.company, data.city
    organisation.registration, application.details = data.registration, data.details
    application.status, application.reason, application.submitted_at = "pending", None, now()
    application.reviewed_at = application.reviewed_by = None
    _tell_admins(db, user)
    audit(db, user, "application.resubmitted", application.id)
    db.commit()
    return user


def decide(
    db: Session, settings: Settings, admin: User, application_id: str, status: str, reason: str
) -> Application:
    application = db.get(Application, application_id)
    if not application or not application.user.email_verified_at:
        raise AppError(404, "notFound")
    if application.status != "pending":
        raise AppError(409, "stateConflict")
    if status == "rejected" and not reason:
        raise AppError(422, "checkFields", {"reason": "reasonRequired"})
    application.status = status
    application.reason = reason or None
    application.reviewed_at, application.reviewed_by = now(), admin.id
    mailer.application_decided(db, settings, application.user, status == "approved", application.reason)
    audit(db, admin, f"application.{status}", application.id, reason=application.reason)
    db.commit()
    return application


# --- Administration ---------------------------------------------------------------------------------


def set_status(db: Session, settings: Settings, admin: User, user_id: str, status: str, reason: str) -> User:
    """Suspending signs the person out everywhere and hides their lots. Lifting it restores both."""
    user = db.get(User, user_id)
    if not user:
        raise AppError(404, "notFound")
    if user.id == admin.id:  # So at least one administrator always stays active.
        raise AppError(409, "ownAccount")
    if user.deleted_at or user.status == status:
        raise AppError(409, "stateConflict")
    if status == "suspended":
        if not reason:
            raise AppError(422, "checkFields", {"reason": "required"})
        db.execute(delete(UserSession).where(UserSession.user_id == user.id))
        db.execute(delete(EmailToken).where(EmailToken.user_id == user.id, EmailToken.purpose == "reset"))
    user.status = status
    mailer.status_changed(db, settings, user, reason)
    audit(db, admin, f"account.{'suspended' if status == 'suspended' else 'reactivated'}", user.id,
          **({"reason": reason} if reason else {}))  # fmt: skip
    db.commit()
    return user
