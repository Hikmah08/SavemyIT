import pytest
from app.core.config import Settings

def test_sqlite_fallback_in_development():
    """In development without DATABASE_URL, fallback to SQLite."""
    s = Settings(ENVIRONMENT="development", DATABASE_URL=None)
    assert "sqlite:///" in s.db_url
    assert not s.is_production

def test_database_url_precedence():
    """DATABASE_URL takes precedence when set."""
    custom_url = "postgresql://myuser:mypassword@db.host.com:5432/mydb"
    s = Settings(ENVIRONMENT="development", DATABASE_URL=custom_url)
    assert s.db_url.startswith("postgresql+psycopg2://")
    assert "myuser:mypassword@db.host.com:5432/mydb" in s.db_url

def test_postgres_protocol_normalization():
    """postgres:// is normalized to postgresql+psycopg2://."""
    legacy_url = "postgres://usr:pwd@ep-xy.railway.app:5432/railway"
    s = Settings(ENVIRONMENT="production", DATABASE_URL=legacy_url)
    assert s.db_url.startswith("postgresql+psycopg2://")
    assert s.is_production

def test_postgresql_driver_preservation():
    """postgresql+psycopg2:// is preserved without double-injection."""
    explicit_url = "postgresql+psycopg2://usr:pwd@host:5432/db"
    s = Settings(ENVIRONMENT="production", DATABASE_URL=explicit_url)
    assert s.db_url == explicit_url

def test_production_missing_database_url_raises_error():
    """Refuse to start in production if DATABASE_URL is missing."""
    s = Settings(ENVIRONMENT="production", DATABASE_URL=None)
    with pytest.raises(ValueError) as exc:
        _ = s.db_url
    assert "CRITICAL STARTUP ERROR" in str(exc.value)
    assert "DATABASE_URL must be set in production" in str(exc.value)
