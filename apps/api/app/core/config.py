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

    # Authentication, Refresh Sessions & Ephemeral WebSocket Tickets
    jwt_secret_key: str = "maitreyi-dev-supabase-compatible-jwt-secret-key-change-in-prod"
    supabase_jwt_secret: str = ""
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24
    refresh_token_expire_days: int = 14
    ws_ticket_expire_seconds: int = 60

    # Execution Engine
    execution_provider: Literal["auto", "judge0", "local_sandbox"] = "auto"
    judge0_api_url: str = "http://localhost:2358"
    judge0_api_key: str = ""
    execution_timeout_seconds: float = 5.0
    execution_memory_limit_kb: int = 256000
    execution_max_processes: int = 32
    enable_code_security_guard: bool = True

    # Multi-Tier LLM Intelligence Layer:
    # "auto" -> Cloud (OpenAI / Gemini / Groq / Moonshot Kimi) if API key present
    #        -> Local LLM (Ollama / LM Studio preferring Qwen or Kimi) if reachable
    #        -> Explicit Heuristic fallback (transparently flagged in API & UI)
    llm_provider: Literal["auto", "openai_compatible", "local_llm", "heuristic"] = "auto"

    # Tier 1: Cloud OpenAI-Compatible Credentials (set ANY ONE in .env to activate cloud AI)
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    llm_primary_model: str = "gpt-4o-mini"
    llm_secondary_model: str = "gpt-4o-mini"

    gemini_api_key: str = ""
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai"
    gemini_model: str = "gemini-2.5-flash"

    groq_api_key: str = ""
    groq_base_url: str = "https://api.groq.com/openai/v1"
    groq_model: str = "qwen/qwen3-32b"

    moonshot_api_key: str = ""
    moonshot_base_url: str = "https://api.moonshot.ai/v1"
    kimi_model: str = "kimi-k2-0711-preview"

    # Tier 2: Automatic Local LLM Fallback (Ollama / LM Studio / vLLM — prefers Qwen & Kimi)
    local_llm_enabled: bool = True
    ollama_base_url: str = "http://localhost:11434"
    lmstudio_base_url: str = "http://localhost:1234/v1"
    local_llm_preferred_models: list[str] = Field(
        default_factory=lambda: [
            "qwen2.5-coder:7b",
            "qwen2.5-coder:3b",
            "qwen3:8b",
            "qwen2.5:7b",
            "kimi",
            "llama3:8b",
            "llama3.2:1b",
        ]
    )

    llm_timeout_seconds: float = 35.0
    llm_max_retries: int = 1
    llm_circuit_breaker_threshold: int = 3
    llm_circuit_breaker_cooldown_seconds: float = 30.0

    # Founder Demo Gating & Tenant Sandbox Security (Phase 0)
    # Disabled by default in production unless explicitly enabled via ENABLE_FOUNDER_DEMO=true
    enable_founder_demo: bool = True
    allow_founder_demo_in_production: bool = False
    founder_demo_reset_secret: str = ""

    # Repository Sandbox Execution & Quotas (Phase 0 & Phase 4)
    # "docker_isolated": disposable network-disabled container (`docker run --rm --network=none ...`)
    # "auto": prefers disposable Docker container; permits clean staging local dev runner ONLY in development/test when allow_local_dev_repo_runner=True
    repo_execution_mode: Literal["docker_isolated", "auto"] = "auto"
    repo_sandbox_docker_image: str = "python:3.12-slim"
    allow_local_dev_repo_runner: bool = True
    repo_workspace_max_files: int = 40
    repo_workspace_max_bytes: int = 2_000_000
    repo_workspace_max_active_per_user: int = 15
    repo_workspace_ttl_hours: int = 24

    # Seeding & Isolated Repo Workspaces
    auto_create_schema_in_dev: bool = True
    auto_seed_questions: bool = True
    datasets_dir: Path = DEFAULT_DATASETS_DIR
    repo_workspaces_root: Path = REPO_ROOT / ".maitreyi_workspaces"

    @property
    def is_founder_demo_allowed(self) -> bool:
        if not self.enable_founder_demo:
            return False
        if self.environment in {"production", "staging"} and not self.allow_founder_demo_in_production:
            return False
        return True

    @property
    def effective_jwt_secret(self) -> str:
        return self.supabase_jwt_secret or self.jwt_secret_key


@lru_cache
def get_settings() -> Settings:
    return Settings()
