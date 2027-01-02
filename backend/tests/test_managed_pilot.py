"""Guarded managed-pilot configuration; all addresses/credentials below are fictitious."""

import pytest
from pydantic import ValidationError
from test_email_pilot import settings_for

from app.config import Settings

REF = "abcdefghijklmnopqrst"


def pilot_dsn(ref=REF, role="scrapintel_runtime", tls="verify-full", port=5432):
    return f"postgresql+psycopg://{role}.{ref}:fixture-only@pooler.example.pooler.supabase.com:{port}/postgres?sslmode={tls}"


def test_managed_pilot_config_without_local_volume(tmp_path):
    s = settings_for(tmp_path, pilot_database_project=REF, database_dsn=pilot_dsn())
    assert s.database_url == pilot_dsn()
    assert "fixture-only" not in repr(s)
    assert not s.shared_sandbox


@pytest.mark.parametrize(
    "changes",
    [
        {"pilot_database_project": ""},
        {"pilot_database_project": "wrlmhohsuvvdnrmjxtqg", "database_dsn": pilot_dsn("wrlmhohsuvvdnrmjxtqg")},
        {"pilot_database_project": "ezfnfaqkcdojgqngfybg", "database_dsn": pilot_dsn("ezfnfaqkcdojgqngfybg")},
        {"database_dsn": pilot_dsn(role="postgres")},
        {"database_dsn": pilot_dsn(tls="require")},
        {"database_dsn": pilot_dsn(port=6543)},
        {"database_dsn": pilot_dsn("bbbbbbbbbbbbbbbbbbbb")},
        {"database_dsn": pilot_dsn().replace("pooler.example.pooler.supabase.com", "other.example")},
        {"public_url": "https://scrapintel-sandbox-api.onrender.com"},
        {"shared_sandbox": True},
    ],
)
def test_pilot_cannot_use_test_db_or_insecure_runtime(tmp_path, changes):
    with pytest.raises(ValidationError) as error:
        settings_for(tmp_path, **({"pilot_database_project": REF, "database_dsn": pilot_dsn()} | changes))
    assert "fixture-only" not in str(error.value)


def test_managed_pilot_ref_cannot_leak_into_development():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, pilot_database_project=REF)
