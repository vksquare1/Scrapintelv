import logging
import re
import time
from contextlib import asynccontextmanager
from threading import Event, Thread

from fastapi import Depends, FastAPI, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import errors, mail_delivery, photos
from .config import ROOT, Settings, get_settings
from .db import Database
from .deps import Db, approved
from .errors import AppError, error_response
from .routers import (
    account,
    admin,
    auth,
    bookings,
    catalogue,
    contacts,
    dev,
    discovery,
    exports,
    files,
    intel,
    lots,
    market,
    notices,
    overview,
    trade,
)  # fmt: skip
from .security import RateLimiter

log = logging.getLogger("scrapintel")
MAX_BODY = 1_000_000
HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; media-src 'self'; "
        "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    ),
}


def _refusal(request: Request, settings: Settings):
    """Checks for requests that change data, before anything reads the body."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return None
    origin = request.headers.get("origin")
    own = f"{request.url.scheme}://{request.headers.get('host')}"
    if origin and origin not in {own, settings.public_url, *settings.dev_origins}:
        return error_response(403, "forbidden")
    if "transfer-encoding" in request.headers:
        return error_response(411, "badRequest")
    length = request.headers.get("content-length", "0")
    photo = request.url.path == "/api/photos"
    if not length.isdigit() or int(length) > (photos.MAX_BYTES if photo else MAX_BODY):
        return error_response(413, "photoTooLarge" if photo else "tooLarge")
    # Forms on other sites can't send these types without a CORS preflight, which is never granted.
    expected = "image/" if photo else "application/json"
    if int(length) and not request.headers.get("content-type", "").startswith(expected):
        return error_response(415, "badRequest")
    return None


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        stop, worker = Event(), None
        if settings.env == "pilot" and settings.mail_mode in ("smtp", "resend"):
            worker = Thread(
                target=mail_delivery.run_worker,
                args=(app.state.database, settings, stop),
                name="pilot-mail-delivery",
                daemon=True,
            )
            worker.start()
        try:
            yield
        finally:
            stop.set()
            if worker:
                # SMTP operations use finite timeouts; an unfinished claim is recoverable on restart.
                worker.join(timeout=15)
            app.state.database.engine.dispose()

    app = FastAPI(title="ScrapIntel API", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.state.settings = settings
    app.state.database = Database(settings.database_url)
    app.state.limiter = RateLimiter()
    errors.install(app)

    @app.middleware("http")
    async def guard(request: Request, call_next):
        started = time.perf_counter()
        response = _refusal(request, settings) or await call_next(request)
        response.headers.update(HEADERS)
        if settings.public_url.startswith("https://"):
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        if request.url.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
            elapsed = (time.perf_counter() - started) * 1000
            log.info("%s %r %s %.0fms", request.method, request.url.path, response.status_code, elapsed)
        return response

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts)

    @app.get("/api/health")
    def health(db: Db):
        db.execute(text("SELECT 1 FROM users LIMIT 1"))  # Fails if migrations haven't run.
        return {
            "status": "ok",
            "environment": settings.env,
            "outbox": settings.env == "development",
            "database": (
                "supabase-pilot"
                if settings.database_dsn and settings.env == "pilot"
                else "supabase-sandbox"
                if settings.database_dsn
                else "sqlite"
            ),
            "shared_sandbox": settings.shared_sandbox,
            "registration_open": settings.env in ("development", "test", "pilot"),
            "registration_policy": (
                "invitation-only"
                if settings.env == "pilot"
                else "local-test"
                if settings.env in ("development", "test")
                else "closed"
            ),
            "mail_mode": settings.mail_mode,
            "payment_mode": settings.payment_mode,
        }

    for module in (
        auth,
        account,
        admin,
        lots,
        market,
        contacts,
        bookings,
        files,
        overview,
        notices,
        intel,
        exports,
        catalogue,
        discovery,
        trade,
    ):
        app.include_router(module.router)
    if settings.env == "development":
        app.include_router(dev.router)
    elif settings.env == "demo":  # The messages contain links that open accounts.
        app.include_router(dev.router, dependencies=[Depends(approved("admin"))])

    build = ROOT / "react-dist"
    build.mkdir(exist_ok=True)  # Before the first build, a missing folder would answer 500 instead of 404.
    app.mount("/react", StaticFiles(directory=build), name="react")

    @app.get("/assets/{name}")
    def asset(name: str):
        if not re.fullmatch(r"asset-\d\d\.(jpg|mp4)", name) or not (ROOT / "assets" / name).is_file():
            raise AppError(404, "notFound")
        return FileResponse(ROOT / "assets" / name, headers={"Cache-Control": "public, max-age=3600"})

    @app.get("/{path:path}")
    def single_page_app(path: str):
        if path.startswith(("api/", "assets/")) or not (build / "index.html").is_file():
            raise AppError(404, "notFound")
        return FileResponse(build / "index.html", headers={"Cache-Control": "no-cache"})

    return app
