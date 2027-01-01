from alembic import context

from app import models  # noqa: F401  (registers the tables)
from app.config import get_settings
from app.db import Base, SANDBOX_LOCK, UTCDateTime, make_engine


def render_item(kind, item, _autogen_context):
    # Keeps migrations free of application imports, so later refactoring can't break old ones.
    return "sa.DateTime()" if kind == "type" and isinstance(item, UTCDateTime) else False


url = context.config.attributes.get("url") or get_settings().database_url
engine = make_engine(url)
try:
    with engine.connect() as connection:
        if engine.dialect.name == "postgresql":
            # Use native ALTER TABLE; serialize schema changes with application writers.
            context.configure(connection=connection, target_metadata=Base.metadata,
                              render_as_batch=False, render_item=render_item)
            with context.begin_transaction():
                connection.exec_driver_sql(f"SELECT pg_advisory_xact_lock({SANDBOX_LOCK})")
                context.run_migrations()
        else:
            # Changing a constraint copies the table and drops the old one, which SQLite would refuse or answer by
            # breaking links, while other tables point to it. Only possible before the transaction starts.
            connection.connection.driver_connection.execute("PRAGMA foreign_keys=OFF")
            # Batch mode: SQLite can't alter most column properties in place.
            context.configure(
                connection=connection,
                target_metadata=Base.metadata,
                render_as_batch=True,
                render_item=render_item,
            )
            with context.begin_transaction():
                context.run_migrations()
                broken = connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall()
                if broken:
                    raise RuntimeError(f"The migration would break links between records: {broken[:5]}")
finally:
    engine.dispose()

