import pytest


@pytest.fixture(autouse=True)
def use_sqlite_for_unit_tests(monkeypatch):
    """Unit tests run on an isolated SQLite file even if DATABASE_URL is set in the shell."""
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("POSTGRES_URL", raising=False)
