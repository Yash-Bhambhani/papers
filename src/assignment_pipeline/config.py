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

    refinement_enabled: bool = True
    refinement_url: str = "https://expensive-brena-code-lab-6453967e.koyeb.app/humanize"
    refinement_model: str = "University"
    refinement_max_attempts: int = 2
    refinement_timeout_seconds: int = 180

    @field_validator("max_pdf_size_mb")
    @classmethod
    def validate_max_pdf_size(cls, value: int) -> int:
        if not 1 <= value <= 100:
            raise ValueError("MAX_PDF_SIZE_MB must be between 1 and 100")
        return value

    @field_validator("refinement_max_attempts")
    @classmethod
    def validate_refinement_attempts(cls, value: int) -> int:
        if not 1 <= value <= 10:
            raise ValueError("REFINEMENT_MAX_ATTEMPTS must be between 1 and 3")
        return value

    @field_validator("refinement_timeout_seconds")
    @classmethod
    def validate_refinement_timeout(cls, value: int) -> int:
        if not 5 <= value <= 600:
            raise ValueError("REFINEMENT_TIMEOUT_SECONDS must be between 5 and 600")
        return value


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
