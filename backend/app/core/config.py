import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PROJECT_NAME: str = "SavemyIT API"
    VERSION: str = "1.1.0"
    API_V1_STR: str = "/api/v1"
    
    # Storage & SQLite
    DATA_DIR: str = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
    DB_PATH: str = os.path.join(DATA_DIR, "savemyit.json")
    SQLITE_URL: str = f"sqlite:///{os.path.join(DATA_DIR, 'savemyit.db')}"
    UPLOADS_DIR: str = os.path.join(DATA_DIR, "uploads")
    
    # Auth & Security
    SECRET_KEY: str = "savemyit-local-dev-secret-key-replace-in-production-123456789"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days
    
    # CORS
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    
    # Optional LLM
    OPENAI_API_KEY: str | None = None
    
    class Config:
        env_file = ".env"
        extra = "ignore"

settings = Settings()

# Ensure local directories exist
os.makedirs(settings.DATA_DIR, exist_ok=True)
os.makedirs(settings.UPLOADS_DIR, exist_ok=True)
