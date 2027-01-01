from functools import lru_cache

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    gemini_api_key: SecretStr
    gemini_model: str = "gemini-helium"
    groq_api_key: SecretStr | None = None
    groq_model: str = "qwen/qwen3.8-27b"
    max_pdf_size_mb: int = 15

    @field_validator("max_pdf_size_mb")
    @classmethod
    def validate_max_pdf_size(cls, value: int) -> int:
        if not 1 <= value <= 100:
            raise ValueError("MAX_PDF_SIZE_MB must be between 1 and 100")
        return value


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
