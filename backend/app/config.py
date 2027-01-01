import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

BACKEND = Path(__file__).resolve().parent.parent
ROOT = BACKEND.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SCRAPINTEL_", env_file=BACKEND / ".env", extra="ignore", hide_input_in_errors=True
    )

    env: Literal["development", "test", "demo", "production"] = "development"
    host: str = "127.0.0.1"
    port: int = 4183
    database_path: Path = BACKEND / "data" / "scrapintel.db"
    database_dsn: SecretStr | None = None  # optional, dedicated Supabase sandbox only
    shared_sandbox: bool = False  # explicit opt-in for authenticated hosted fixture
    public_url: str = "http://127.0.0.1:4183"
    allowed_hosts: list[str] = ["127.0.0.1", "localhost"]
    # The Vite dev server proxies /api but keeps the browser's own Origin.
    dev_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    mail_mode: Literal["outbox"] = "outbox"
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
