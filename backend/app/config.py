import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

BACKEND = Path(__file__).resolve().parent.parent
ROOT = BACKEND.parent
MAILBOX = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SCRAPINTEL_", env_file=BACKEND / ".env", extra="ignore", hide_input_in_errors=True
    )

    env: Literal["development", "test", "demo", "pilot", "production"] = "development"
    host: str = "127.0.0.1"
    port: int = 4183
    database_path: Path = BACKEND / "data" / "scrapintel.db"
    database_dsn: SecretStr | None = None  # dedicated managed database, never a browser key
    pilot_database_project: str = ""  # separately provisioned invite-only pilot project reference
    shared_sandbox: bool = False  # explicit opt-in for authenticated hosted fixture
    public_url: str = "http://127.0.0.1:4183"
    allowed_hosts: list[str] = ["127.0.0.1", "localhost"]
    # The Vite dev server proxies /api but keeps the browser's own Origin.
    dev_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    mail_mode: Literal["outbox", "smtp", "resend"] = "outbox"
    # Real email only in an explicitly approved, isolated pilot. No public sign-up flood.
    pilot_approved: bool = False
    pilot_allowed_emails: list[str] = []
    smtp_host: str = ""
    smtp_port: Literal[465, 587] = 587
    smtp_username: str = ""
    smtp_password: SecretStr | None = None
    smtp_from: str = ""
    resend_api_key: SecretStr | None = None
    resend_from: str = ""
    # The buyer chooses the outcome of a payment; no money moves.
    payment_mode: Literal["simulated"] = "simulated"

    # Public demo only. With the same password for both, every guest can be administrator.
    demo_password: str = ""
    demo_admin_password: str = ""

    session_hours: int = 12
    session_idle_minutes: int = 120
    verify_token_hours: int = 24
    reset_token_minutes: int = 30
    lock_after_failures: int = 5
    lock_after_failures_any_ip: int = 30
    lock_minutes: int = 15
    rate_limits: bool = True

    @model_validator(mode="after")
    def safe_for_environment(self):
        loopback = {"127.0.0.1", "localhost", "::1"}
        if self.env == "production":
            # Outbox emails are never delivered, so nobody could verify or reset an account.
            raise ValueError(
                "Production start is blocked: no real email or payment provider is configured yet"
            )
        if self.env == "pilot":
            return self._safe_pilot()
        if (
            self.mail_mode != "outbox"
            or self.pilot_approved
            or self.pilot_database_project
            or self.pilot_allowed_emails
            or self.resend_api_key
            or self.resend_from
        ):
            raise ValueError("Real email and pilot permissions may only be configured in pilot mode")
        if self.shared_sandbox:
            if (
                self.env != "demo"
                or not self.database_dsn
                or self.public_url != "https://scrapintelv.vercel.app"
                or self.demo_password == self.demo_admin_password
                or min(len(self.demo_password), len(self.demo_admin_password)) < 16
            ):
                raise ValueError(
                    "Shared sandbox requires HTTPS demo, database and distinct 16+ character passwords"
                )
        if self.database_dsn:
            # Local development or explicitly opted-in authenticated fixture only.
            if not self.shared_sandbox and (self.env != "development" or self.host not in loopback):
                raise ValueError("The Supabase sandbox is restricted to development or approved shared demo")
            try:
                url = make_url(self.database_dsn.get_secret_value())
                ref = "wrlmhohsuvvdnrmjxtqg"
                allowed_roles = (
                    {"scrapintel_runtime"} if self.shared_sandbox else {"postgres", "scrapintel_runtime"}
                )
                direct = url.host == f"db.{ref}.supabase.co" and url.username in allowed_roles
                pooler = bool(
                    url.host
                    and url.host.endswith(".pooler.supabase.com")
                    and url.username in {f"{role}.{ref}" for role in allowed_roles}
                )
                if not (
                    url.drivername == "postgresql+psycopg"
                    and (direct or pooler)
                    and url.port == 5432
                    and url.database == "postgres"
                    and url.password
                    and set(url.query) <= {"sslmode", "sslrootcert"}
                    and url.query.get("sslmode") in (None, "require", "verify-ca", "verify-full")
                ):
                    raise ValueError()
            except Exception:
                raise ValueError(
                    "Use the dedicated ScrapIntel Supabase direct/session-pooler psycopg URL, port 5432"
                ) from None
            # Keep upload directories and the local process lock independent from SQLite.
            if self.database_path == BACKEND / "data" / "scrapintel.db":
                self.database_path = BACKEND / "data" / "supabase-sandbox" / "scrapintel.db"
        if self.env == "demo":
            return self._safe_demo()
        if self.host not in loopback:
            raise ValueError("Development mode exposes the email outbox and must stay on a loopback address")
        return self

    def _safe_demo(self):
        if not self.public_url.startswith("https://"):
            raise ValueError("The demo needs an https:// public URL")
        if min(len(self.demo_password), len(self.demo_admin_password)) < 12:
            raise ValueError("The demo needs two passwords of at least 12 characters")
        self.dev_origins = []
        if own := os.environ.get("RENDER_EXTERNAL_HOSTNAME"):
            self.allowed_hosts = [*self.allowed_hosts, own]
        return self

    def _safe_pilot(self):
        # A separate service and a fresh, durable SQLite volume are required. The dedicated
        # Supabase sandbox and public demo stores must never hold these invited accounts.
        site = urlsplit(self.public_url)
        if (
            site.scheme != "https"
            or not site.hostname
            or site.username
            or site.password
            or site.path
            or site.query
            or site.fragment
            or site.hostname
            in {
                "localhost",
                "127.0.0.1",
                "::1",
                "scrapintelv.vercel.app",
                "scrapintel-nexora-demo.vercel.app",
                "scrapintel-sandbox-api.onrender.com",
            }
        ):
            raise ValueError("The pilot needs its own canonical HTTPS origin, separate from the public demos")
        # A distinct durable database is mandatory. A managed pilot project can
        # survive a free web host's ephemeral filesystem; neither existing test
        # project nor an owner/admin database credential may be used.
        path = self.database_path.resolve()
        if self.shared_sandbox or self.demo_password or self.demo_admin_password:
            raise ValueError("Pilot cannot use fixture settings")
        if self.database_dsn:
            self._validate_pilot_database()
            # Only the process lock uses local disk; records and photos use Postgres.
            if self.database_path == BACKEND / "data" / "scrapintel.db":
                self.database_path = BACKEND / "data" / "managed-pilot" / "scrapintel.db"
        elif (
            self.pilot_database_project
            or not self.database_path.is_absolute()
            or path.is_relative_to(BACKEND / "data")
            or not path.parent.is_dir()
        ):
            raise ValueError(
                "Pilot requires a dedicated, existing durable database directory (not fixture data)"
            )
        normalised = list(dict.fromkeys(email.strip().lower() for email in self.pilot_allowed_emails))
        smtp_ready = (
            self.mail_mode == "smtp"
            and self.smtp_host
            and re.fullmatch(r"[A-Za-z0-9.-]+", self.smtp_host)
            and self.smtp_username
            and self.smtp_password
            and self.smtp_password.get_secret_value()
            and MAILBOX.fullmatch(self.smtp_from)
            and not self.resend_api_key
            and not self.resend_from
        )
        resend_ready = (
            self.mail_mode == "resend"
            and self.resend_api_key
            and self.resend_api_key.get_secret_value().startswith("re_")
            and MAILBOX.fullmatch(self.resend_from)
            and not any((self.smtp_host, self.smtp_username, self.smtp_password, self.smtp_from))
        )
        if (
            not self.pilot_approved
            or not normalised
            or len(normalised) > 100
            or any(not MAILBOX.fullmatch(email) for email in normalised)
            or not (smtp_ready or resend_ready)
            or not self.rate_limits
        ):
            raise ValueError(
                "Pilot requires approval, invited mailboxes, TLS SMTP or Resend HTTPS, and rate limits"
            )
        self.pilot_allowed_emails = normalised
        self.dev_origins = []
        if own := os.environ.get("RENDER_EXTERNAL_HOSTNAME"):
            self.allowed_hosts = [*self.allowed_hosts, own]
        self.allowed_hosts = [*self.allowed_hosts, site.hostname]
        return self

    def _validate_pilot_database(self) -> None:
        ref = self.pilot_database_project
        try:
            url = make_url(self.database_dsn.get_secret_value())
            valid_ref = re.fullmatch(r"[a-z0-9]{20}", ref) and ref not in {
                "wrlmhohsuvvdnrmjxtqg",
                "ezfnfaqkcdojgqngfybg",
            }
            direct = url.host == f"db.{ref}.supabase.co" and url.username == "scrapintel_runtime"
            pooler = (
                url.host
                and url.host.endswith(".pooler.supabase.com")
                and url.username == f"scrapintel_runtime.{ref}"
            )
            if not (
                valid_ref
                and url.drivername == "postgresql+psycopg"
                and (direct or pooler)
                and url.port == 5432
                and url.database == "postgres"
                and url.password
                and set(url.query) <= {"sslmode", "sslrootcert"}
                and url.query.get("sslmode") == "verify-full"
            ):
                raise ValueError()
        except Exception:
            raise ValueError(
                "Pilot needs an approved separate Supabase project, restricted runtime role and verified TLS"
            ) from None

    @property
    def upload_path(self) -> Path:
        return self.database_path.parent / "uploads"

    @property
    def database_url(self) -> str:
        if self.database_dsn:
            return self.database_dsn.get_secret_value()
        return f"sqlite:///{self.database_path.as_posix()}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
