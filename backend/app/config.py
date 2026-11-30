from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Application settings loaded from .env."""

    model_config = SettingsConfigDict(
        env_file=[str(ROOT_DIR / ".env"), ".env"],
        env_file_encoding="utf-8",
        extra="ignore",
    )

    groq_api_key: str = ""
    groq_chat_model: str = "openai/gpt-oss-120b"
    gemini_api_key: str = ""
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "https://cloud.langfuse.com"

    database_url: str = "sqlite:///./jansetu.db"
    data_dir: str = ""
    chroma_dir: str = ""
    pii_hash_salt: str = "jansetu-dev-salt-change-in-prod"
    webhook_hmac_secret: str = "jansetu-webhook-secret-change-in-prod"
    allowed_origins: str = "http://localhost:5173"

    @property
    def resolved_data_dir(self) -> Path:
        if self.data_dir.strip():
            return Path(self.data_dir.strip())
        return BACKEND_DIR / "data"

    @property
    def resolved_chroma_dir(self) -> Path:
        if self.chroma_dir.strip():
            return Path(self.chroma_dir.strip())
        return BACKEND_DIR / "chroma_db"

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]


settings = Settings()
