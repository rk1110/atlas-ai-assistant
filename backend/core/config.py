"""Typed application settings, read from environment variables (and `.env` when run locally).

Why Pydantic Settings instead of `os.environ[...]` scattered around the code:
- Every setting is declared once, with a type. A missing required value or a wrong type fails
  at startup with a clear error, instead of crashing mid-request later.
- Secrets are `SecretStr`, so they print as '**********' in logs, tracebacks and reprs.
- Inside Docker the values come from the container's environment (docker-compose.yml);
  when you run code on your Mac they are read from the repo-root `.env` file.
"""

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/core/config.py -> parents[2] is the repo root (/app inside the container).
REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        # .env also holds Langfuse/MinIO server secrets the backend doesn't use; ignore them.
        extra="ignore",
    )

    # --- LLM providers (optional: a missing key just marks those models unavailable) ---
    anthropic_api_key: SecretStr | None = None
    ollama_api_key: SecretStr | None = None
    ollama_base_url: str = "http://localhost:11434"
    # Phase 8: mlx_lm.server on your Mac (OpenAI-compatible), reached from Docker. Base model on
    # 8080, base + LoRA adapter on 8081; see docs/finetune.md. Unavailable unless they're running.
    mlx_base_url: str = "http://host.docker.internal:8080/v1"
    mlx_lora_url: str = "http://host.docker.internal:8081/v1"

    # --- Data stores ---
    database_url: str
    test_database_url: str | None = (
        None  # pytest swaps this in for database_url (tests/conftest.py)
    )
    redis_url: str | None = None

    # --- Login (Phase 7) ---
    # Signs the session tokens: anyone who has it can log in as anyone. 32+ random bytes.
    auth_secret: SecretStr | None = None
    demo_password: SecretStr | None = None  # shared by the demo accounts (scripts.seed_users)
    # GraphRAG (Phase 3). No password = graph features off; the rest of the app still works.
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: SecretStr | None = None

    # --- Observability (Langfuse). Keys missing = tracing off, app still works ---
    langfuse_host: str = "http://localhost:3001"  # where the SDK sends traces
    langfuse_public_key: str | None = None
    langfuse_secret_key: SecretStr | None = None
    langfuse_environment: str = "local"  # filter traces by environment in the Langfuse UI
    langfuse_ui_url: str = "http://localhost:3001"  # what your browser opens (trace links)
    langfuse_project_id: str = "atlas"  # matches LANGFUSE_INIT_PROJECT_ID in docker-compose.yml

    # --- HTTP ---
    # Browser origins allowed to call the API (CORS). JSON list in env: CORS_ORIGINS='["..."]'
    cors_origins: list[str] = ["http://localhost:3000"]

    # --- App behaviour ---
    assistant_name: str = "Atlas"  # fills $assistant_name in prompts; rename the product here
    chat_history_limit: int = 20  # messages re-sent to the model each turn (short-term memory)

    # --- Versioned config that lives in the repo, not in .env ---
    models_file: Path = REPO_ROOT / "config" / "models.yaml"
    rag_file: Path = REPO_ROOT / "config" / "rag.yaml"
    prompts_dir: Path = REPO_ROOT / "prompts"

    @field_validator(
        "anthropic_api_key",
        "ollama_api_key",
        "langfuse_public_key",
        "langfuse_secret_key",
        "neo4j_password",
        mode="before",
    )
    @classmethod
    def empty_means_missing(cls, value: object) -> object:
        """docker-compose passes unset optional keys as "" (`${VAR:-}`); treat that as None."""
        return None if value == "" else value


@lru_cache
def get_settings() -> Settings:
    """One shared Settings instance. Cached so `.env` is parsed once, and usable as a
    FastAPI dependency (tests override it with `app.dependency_overrides`)."""
    return Settings()
