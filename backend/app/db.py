"""SQLite and optional managed PostgreSQL sandbox access.

Requests that change data take the write lock when their transaction begins (BEGIN IMMEDIATE), so a
read-check-write sequence can't interleave with another writer. Slow work such as password hashing must
happen outside a transaction.
"""

from collections.abc import Iterator
from datetime import UTC, datetime

from fastapi import Request
from sqlalchemy import DateTime, MetaData, TypeDecorator, create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


def now() -> datetime:
    return datetime.now(UTC)


class UTCDateTime(TypeDecorator):
    """SQLite drops time zones; store UTC and give back aware datetimes."""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return None if value is None else value.astimezone(UTC).replace(tzinfo=None)

    def process_result_value(self, value, dialect):
        return None if value is None else value.replace(tzinfo=UTC)


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(column_0_label)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


# Global transaction lock preserves the existing small-volume SQLite write semantics.
# Scope: this dedicated database only, not a production concurrency strategy.
SANDBOX_LOCK = 518170240


def make_engine(url: str):
    parsed = make_url(url)
    if parsed.get_backend_name() == "postgresql":
        engine = create_engine(
            url,
            pool_pre_ping=True,
            pool_size=4,
            max_overflow=1,
            hide_parameters=True,
            connect_args={"connect_timeout": 10, "sslmode": parsed.query.get("sslmode", "require")},
        )

        @event.listens_for(engine, "connect")
        def select_private_schema(connection, _record):
            # Persist the search path for the session-pooler/direct connection.
            previous = connection.autocommit
            connection.autocommit = True
            try:
                with connection.cursor() as cursor:
                    cursor.execute("SET search_path TO scrapintel_app, pg_catalog")
                    cursor.execute("SELECT current_schema()")
                    if cursor.fetchone()[0] != "scrapintel_app":
                        raise RuntimeError("Dedicated ScrapIntel sandbox schema is missing")
            finally:
                connection.autocommit = previous

        @event.listens_for(engine, "begin")
        def lock_writer(connection):
            if connection.get_execution_options().get("immediate", False):
                connection.exec_driver_sql(f"SELECT pg_advisory_xact_lock({SANDBOX_LOCK})")

        return engine
    if parsed.get_backend_name() != "sqlite":
        raise ValueError("Unsupported database adapter")
    engine = create_engine(url, connect_args={"timeout": 10})

    @event.listens_for(engine, "connect")
    def on_connect(connection, _record):
        # Hand transaction control to SQLAlchemy so BEGIN is explicit (see on_begin).
        connection.isolation_level = None
        cursor = connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    @event.listens_for(engine, "begin")
    def on_begin(connection):
        immediate = connection.get_execution_options().get("immediate", False)
        connection.exec_driver_sql("BEGIN IMMEDIATE" if immediate else "BEGIN")

    return engine


class Database:
    def __init__(self, url: str):
        self.engine = make_engine(url)
        self.reader = sessionmaker(self.engine, expire_on_commit=False)
        self.writer = sessionmaker(self.engine.execution_options(immediate=True), expire_on_commit=False)


def get_db(request: Request) -> Iterator[Session]:
    """One session per request. Services commit explicitly; anything uncommitted is rolled back."""
    database: Database = request.app.state.database
    factory = database.reader if request.method in ("GET", "HEAD") else database.writer
    with factory() as session:
        yield session
