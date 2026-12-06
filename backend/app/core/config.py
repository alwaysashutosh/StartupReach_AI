"""Application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


_PARENTS = Path(__file__).resolve().parents
ROOT_DIR = _PARENTS[3] if len(_PARENTS) > 3 else _PARENTS[-1]


class Settings(BaseSettings):
    """Runtime configuration for StartupReach AI."""

    app_name: str = "StartupReach AI"
    app_env: str = "development"
    debug: bool = False

    # MongoDB Atlas via PyMongo Async
    mongodb_uri: str = ""
    mongodb_db_name: str = "startupreach_ai"

    # JWT Security
    jwt_secret_key: str = "dev-only-insecure-secret-override-in-env"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    # CORS
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Admin RBAC (comma-separated emails granted admin role on register/login)
    admin_emails: str = ""

    # Source dataset (read-only)
    csv_source_path: str = str(ROOT_DIR / "Openings_Sheet.csv")

    # Resume Upload & Private Storage (uses GCS if gcs_bucket_name is set; else private local folder)
    resume_max_bytes: int = 5 * 1024 * 1024  # 5 MB
    resume_storage_dir: str = str(ROOT_DIR / "backend" / "uploads" / "resumes")
    gcs_bucket_name: str = ""

    # Optional Local Open-Source LLM (disabled by default; free/offline structured generator used)
    local_llm_enabled: bool = False
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5:3b"

    # Controlled Test Email Sending (strictly locked to authenticated user's own email)
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""

    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def admin_email_list(self) -> set[str]:
        return {e.strip().lower() for e in self.admin_emails.split(",") if e.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
