from fastapi import APIRouter, Depends, Request, Response

from .. import accounts
from ..deps import (
    COOKIE,
    Config,
    CurrentUser,
    Db,
    Ip,
    closed_in_demo,
    limit,
    optional_user,
)
from ..errors import AppError
from ..schemas import (
    ChangePasswordInput,
    EmailInput,
    LoginInput,
    Ok,
    RegisterInput,
    SessionOut,
    TokenPasswordInput,
    UserOut,
)
from ..security import csrf_token

router = APIRouter(prefix="/api/auth", tags=["auth"])
CLOSED = Depends(closed_in_demo)


def _set_cookie(response: Response, settings: Config, token: str) -> None:
    response.set_cookie(
        COOKIE, token, max_age=settings.session_hours * 3600, httponly=True, samesite="lax",
        secure=settings.public_url.startswith("https://"), path="/",
    )  # fmt: skip


def _limit_email(request: Request, settings: Config, email: str) -> None:
    """Stops one mailbox from being flooded. Counts unknown emails too, so a refusal reveals nothing."""
    if settings.env == "pilot" and email not in settings.pilot_allowed_emails:
        raise AppError(403, "pilotInviteRequired")
    if settings.rate_limits:
        request.app.state.limiter.check(f"mail|{email}", 5, 900)


@router.post("/register", status_code=202, dependencies=[CLOSED, limit("register", 10, 3600)])
def register(data: RegisterInput, request: Request, db: Db, settings: Config) -> Ok:
    _limit_email(request, settings, data.email)
    accounts.register(db, settings, data)
    return Ok()


@router.post("/resend-verification", status_code=202, dependencies=[CLOSED, limit("mail", 10, 3600)])
def resend_verification(data: EmailInput, request: Request, db: Db, settings: Config) -> Ok:
    _limit_email(request, settings, data.email)
    accounts.resend_verification(db, settings, data.email)
    return Ok()


@router.post("/verify-email", dependencies=[CLOSED, limit("token", 30, 900)])
def verify_email(data: TokenPasswordInput, db: Db) -> Ok:
    accounts.confirm_email(db, data.token, data.password)
    return Ok()


@router.post("/login", dependencies=[limit("login", 30, 60)])
def login(data: LoginInput, response: Response, db: Db, settings: Config, ip: Ip) -> SessionOut:
    if settings.env == "pilot" and data.email not in settings.pilot_allowed_emails:
        raise AppError(401, "wrongCredentials")
    if settings.env == "demo" and not data.email.endswith("@demo.example.com"):
        raise AppError(401, "wrongCredentials")
    user, token = accounts.sign_in(db, settings, data.email, data.password, ip)
    _set_cookie(response, settings, token)
    return SessionOut(user=UserOut.of(user), csrf=csrf_token(token))


@router.get("/session")
def session(request: Request, db: Db, settings: Config) -> SessionOut:
    """Always 200: being signed out is a normal answer when the page loads."""
    user = optional_user(request, db, settings)
    if not user:
        return SessionOut(user=None)
    return SessionOut(user=UserOut.of(user), csrf=csrf_token(request.cookies[COOKIE]))


@router.post("/logout")
def logout(request: Request, response: Response, user: CurrentUser, db: Db, settings: Config) -> Ok:
    accounts.sign_out(db, request.cookies[COOKIE])
    response.delete_cookie(
        COOKIE, path="/", httponly=True, samesite="lax", secure=settings.public_url.startswith("https://")
    )
    return Ok()


@router.post("/forgot-password", status_code=202, dependencies=[CLOSED, limit("mail", 10, 3600)])
def forgot_password(data: EmailInput, request: Request, db: Db, settings: Config) -> Ok:
    _limit_email(request, settings, data.email)
    accounts.request_reset(db, settings, data.email)
    return Ok()


@router.post("/reset-password", dependencies=[CLOSED, limit("token", 30, 900)])
def reset_password(data: TokenPasswordInput, db: Db, settings: Config, ip: Ip) -> Ok:
    accounts.reset_password(db, settings, data.token, data.password, ip)
    return Ok()


@router.post("/change-password", dependencies=[CLOSED, limit("change-password", 10, 900)])
def change_password(
    data: ChangePasswordInput, response: Response, user: CurrentUser, db: Db, settings: Config
) -> SessionOut:
    if data.current == data.password:
        raise AppError(422, "checkFields", {"password": "samePassword"})
    token = accounts.change_password(db, settings, user, data.current, data.password)
    _set_cookie(response, settings, token)
    return SessionOut(user=UserOut.of(user), csrf=csrf_token(token))
