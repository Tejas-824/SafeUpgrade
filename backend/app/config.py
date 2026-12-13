from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

EMBEDDING_DIM = 384  # output size of BAAI/bge-small-en-v1.5; must match the DB column


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    github_token: str | None = None
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    max_upload_bytes: int = 512 * 1024
    cors_origins: str = "http://localhost:3000"
    llm_base_url: str = "https://api.groq.com/openai/v1"
    llm_api_key: str | None = None
    llm_model: str = "llama-3.3-70b-versatile"
    llm_timeout_seconds: int = 60
    llm_reasoning_effort: str | None = None  # "low" makes gpt-oss models think less, which uses fewer tokens
    llm_daily_limit: int = 60                # max fresh AI reports per day (cached ones are free)
    llm_enabled: bool = True  
    report_rate_limit: int = 20  # max reports per visitor per hour               # kill-switch for the AI
    langfuse_public_key: str | None = None
    langfuse_secret_key: str | None = None
    langfuse_base_url: str = "https://cloud.langfuse.com"

    @field_validator("database_url")
    @classmethod
    def use_psycopg3_driver(cls, value: str) -> str:
        value = value.strip()
        for prefix in ("postgresql://", "postgres://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value[len(prefix):]
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()