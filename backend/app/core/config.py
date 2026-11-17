import os
from urllib.parse import urlsplit
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PROJECT_NAME: str = "SavemyIT API"
    VERSION: str = "1.1.0"
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = "development"

    # Storage & SQLite
    DATA_DIR: str = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
    DB_PATH: str = os.path.join(DATA_DIR, "savemyit.json")
    SQLITE_URL: str = f"sqlite:///{os.path.join(DATA_DIR, 'savemyit.db')}"
    UPLOADS_DIR: str = os.path.join(DATA_DIR, "uploads")

    # Database URL (PostgreSQL in production)
    DATABASE_URL: str | None = None

    # Auth & Security
    SECRET_KEY: str = "savemyit-local-dev-secret-key-replace-in-production-123456789"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days

    # CORS
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    # Production URLs
    FRONTEND_URL: str = "http://localhost:3000"
    BACKEND_PUBLIC_URL: str = "http://localhost:8000"

    # Optional LLM
    OPENAI_API_KEY: str | None = None
    GEMINI_API_KEY: str | None = None

    # Email / SMTP
    SMTP_HOST: str | None = None
    SMTP_PORT: int = 587
    SMTP_USERNAME: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_FROM_EMAIL: str = "noreply@savemyit.app"
    SMTP_FROM_NAME: str = "SavemyIT"

    # Private S3-compatible document storage (for example, Cloudflare R2)
    S3_ENDPOINT_URL: str | None = None
    S3_BUCKET: str | None = None
    S3_ACCESS_KEY_ID: str | None = None
    S3_SECRET_ACCESS_KEY: str | None = None
    S3_REGION: str = "auto"

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.lower() in ("production", "prod")

    @property
    def db_url(self) -> str:
        """
        Determines the active database URL with strict priority and validation:
        1. If DATABASE_URL is provided, normalize it for PostgreSQL/psycopg2.
        2. If in production and DATABASE_URL is missing, fail fast with a clear error.
        3. In development/test, fallback to SQLite.
        """
        if self.DATABASE_URL:
            raw_url = self.DATABASE_URL.strip()
            if self.is_production and not raw_url.startswith(
                ("postgres://", "postgresql://", "postgresql+psycopg2://")
            ):
                raise ValueError(
                    "CRITICAL STARTUP ERROR: DATABASE_URL must use PostgreSQL in production."
                )
            # Standardize postgres:// and postgresql:// to use psycopg2 driver
            if raw_url.startswith("postgres://"):
                raw_url = raw_url.replace("postgres://", "postgresql+psycopg2://", 1)
            elif raw_url.startswith("postgresql://") and "+psycopg2" not in raw_url:
                raw_url = raw_url.replace("postgresql://", "postgresql+psycopg2://", 1)
            return raw_url

        if self.is_production:
            raise ValueError(
                "CRITICAL STARTUP ERROR: DATABASE_URL must be set in production. "
                "SavemyIT refuses to silently fall back to an ephemeral SQLite database in production."
            )

        return self.SQLITE_URL

    def validate_production_settings(self) -> None:
        if not self.is_production:
            return
        if self.SECRET_KEY == "savemyit-local-dev-secret-key-replace-in-production-123456789":
            raise ValueError("CRITICAL STARTUP ERROR: SECRET_KEY must be replaced in production.")
        if self.SECRET_KEY.startswith("REPLACE_WITH_"):
            raise ValueError("CRITICAL STARTUP ERROR: SECRET_KEY must be a real secret in production.")
        if len(self.SECRET_KEY) < 32:
            raise ValueError("CRITICAL STARTUP ERROR: SECRET_KEY must be at least 32 characters in production.")
        frontend = urlsplit(self.FRONTEND_URL)
        if frontend.scheme != "https" or not frontend.netloc or frontend.path not in ("", "/"):
            raise ValueError("CRITICAL STARTUP ERROR: FRONTEND_URL must be an HTTPS origin in production.")
        if not self.CORS_ORIGINS or self.FRONTEND_URL.rstrip("/") not in {
            origin.rstrip("/") for origin in self.CORS_ORIGINS
        }:
            raise ValueError("CRITICAL STARTUP ERROR: CORS_ORIGINS must include FRONTEND_URL in production.")
        if any(
            urlsplit(origin).scheme != "https"
            or not urlsplit(origin).netloc
            or urlsplit(origin).path not in ("", "/")
            or urlsplit(origin).query
            or urlsplit(origin).fragment
            for origin in self.CORS_ORIGINS
        ):
            raise ValueError("CRITICAL STARTUP ERROR: CORS_ORIGINS must contain only HTTPS origins in production.")
        self.db_url

    class Config:
        env_file = ".env"
        extra = "ignore"

settings = Settings()

settings.validate_production_settings()

if not settings.is_production:
    os.makedirs(settings.DATA_DIR, exist_ok=True)
    os.makedirs(settings.UPLOADS_DIR, exist_ok=True)
