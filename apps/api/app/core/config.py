from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[4]
DEFAULT_DATASETS_DIR = REPO_ROOT / "datasets"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "MAITREYI API"
    environment: Literal["development", "test", "staging", "production"] = "development"
    log_level: str = "INFO"
    api_v1_prefix: str = "/api/v1"
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://127.0.0.1:3000"]
    )

    # Database & connection pooling
    database_url: str = "sqlite:///./maitreyi_dev.db"
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_pool_recycle_seconds: int = 1800
    data_retention_days: int = 365

    # Authentication & tokens
    jwt_secret_key: str = "maitreyi-dev-supabase-compatible-jwt-secret-key-change-in-prod"
    supabase_jwt_secret: str = ""
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24
    refresh_token_expire_days: int = 14

    # Execution Engine
    execution_provider: Literal["auto", "judge0", "local_sandbox"] = "auto"
    judge0_api_url: str = "http://localhost:2358"
    judge0_api_key: str = ""
    execution_timeout_seconds: float = 5.0
    execution_memory_limit_kb: int = 256000
    execution_max_processes: int = 32
    enable_code_security_guard: bool = True

    # Modular LLM Intelligence Layer (OpenAI / Gemini OpenAI-compatible + deterministic heuristic fallback)
    llm_provider: Literal["auto", "openai_compatible", "heuristic"] = "auto"
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    llm_primary_model: str = "gpt-4o-mini"
    llm_secondary_model: str = "gpt-4o-mini"
    llm_timeout_seconds: float = 20.0
    llm_max_retries: int = 2

    # Seeding (migrations are authoritative in production)
    auto_create_schema_in_dev: bool = True
    auto_seed_questions: bool = True
    datasets_dir: Path = DEFAULT_DATASETS_DIR

    @property
    def effective_jwt_secret(self) -> str:
        return self.supabase_jwt_secret or self.jwt_secret_key


@lru_cache
def get_settings() -> Settings:
    return Settings()
