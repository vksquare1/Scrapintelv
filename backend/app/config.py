from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND = Path(__file__).resolve().parent.parent
ROOT = BACKEND.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SCRAPINTEL_", env_file=BACKEND / ".env", extra="ignore")

    env: Literal["development", "test", "production"] = "development"
    host: str = "127.0.0.1"
    port: int = 4183
    database_path: Path = BACKEND / "data" / "scrapintel.db"
    public_url: str = "http://127.0.0.1:4183"
    allowed_hosts: list[str] = ["127.0.0.1", "localhost"]
    # The Vite dev server proxies /api but keeps the browser's own Origin.
    dev_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    mail_mode: Literal["outbox"] = "outbox"
    # The buyer chooses the outcome of a payment; no money moves.
    payment_mode: Literal["simulated"] = "simulated"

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
        if self.host not in loopback:
            raise ValueError("Development mode exposes the email outbox and must stay on a loopback address")
        return self

    @property
    def upload_path(self) -> Path:
        return self.database_path.parent / "uploads"

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.database_path.as_posix()}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
