"""Non-network checks: never connect tests to the shared sandbox."""

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.db import Database

DSN = (
    "postgresql+psycopg://postgres.wrlmhohsuvvdnrmjxtqg:fake-test-password"
    "@aws-0-eu-central-1.pooler.supabase.com:5432/postgres?sslmode=require"
)


def test_explicit_sandbox_connection_settings():
    local = Settings(_env_file=None)
    assert local.database_url.startswith("sqlite:")
    sandbox = Settings(_env_file=None, database_dsn=DSN)
    assert sandbox.database_url == DSN
    assert "fake-test-password" not in repr(sandbox)
    assert "supabase-sandbox" in str(sandbox.upload_path)
    db = Database(sandbox.database_url)
    try:
        assert db.engine.dialect.name == "postgresql"
        assert db.engine.hide_parameters
    finally:
        db.engine.dispose()


@pytest.mark.parametrize(
    "changes",
    [
        {"env": "demo"},
        {"env": "production"},
        {"env": "test"},
        {"host": "0.0.0.0"},
        {"database_dsn": DSN.replace("5432", "6543")},
        {"database_dsn": DSN.replace("wrlmhohsuvvdnrmjxtqg", "unrelated")},
        {"database_dsn": DSN.replace("sslmode=require", "sslmode=disable")},
    ],
)
def test_unsafe_cloud_configuration_refused(changes):
    with pytest.raises(ValidationError) as error:
        Settings(_env_file=None, **({"database_dsn": DSN} | changes))
    assert "fake-test-password" not in str(error.value)
