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

def test_production_rejects_sqlite_database_url():
    s = Settings(ENVIRONMENT="production", DATABASE_URL="sqlite:///./local.db")
    with pytest.raises(ValueError, match="must use PostgreSQL"):
        _ = s.db_url

def test_production_rejects_short_secret_key():
    s = Settings(
        ENVIRONMENT="production",
        DATABASE_URL="postgresql://db.host.com:5432/mydb",
        SECRET_KEY="too-short",
    )
    with pytest.raises(ValueError, match="at least 32 characters"):
        s.validate_production_settings()

def test_production_accepts_configured_secret_and_database():
    s = Settings(
        ENVIRONMENT="production",
        DATABASE_URL="postgresql://db.host.com:5432/mydb",
        SECRET_KEY="a" * 64,
        FRONTEND_URL="https://savemyit.vercel.app",
        CORS_ORIGINS=["https://savemyit.vercel.app"],
    )
    s.validate_production_settings()

def test_production_rejects_http_cors_origins():
    s = Settings(
        ENVIRONMENT="production",
        DATABASE_URL="postgresql://db.host.com:5432/mydb",
        SECRET_KEY="a" * 64,
        FRONTEND_URL="https://savemyit.vercel.app",
        CORS_ORIGINS=["http://savemyit.vercel.app"],
    )
    with pytest.raises(ValueError, match="CORS_ORIGINS"):
        s.validate_production_settings()

def test_cors_origins_accept_json_environment_value(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", '["https://savemyit.vercel.app"]')
    s = Settings(_env_file=None)
    assert s.CORS_ORIGINS == ["https://savemyit.vercel.app"]
