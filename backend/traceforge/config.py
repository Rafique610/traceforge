"""App settings. The only place that reads environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL, make_url

ROOT_ENV = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="TRACEFORGE_", env_file=ROOT_ENV, extra="ignore")

    env: Literal["dev", "test", "prod"] = "dev"
    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "traceforge"
    db_user: str = "traceforge"
    db_password: SecretStr = SecretStr("")

    # LLM gateway: any OpenAI-compatible provider
    llm_provider: Literal["ollama", "openrouter", "mistral", "groq", "beatapi", "axforge", "baseten"] = (
        "ollama"
    )
    llm_model: str = "qwen2.5-coder:7b"
    # Hard guard against paid use: only allowlisted providers, openrouter ids must end ':free'.
    llm_free_only: bool = True
    llm_free_allowlist: frozenset[str] = frozenset({"ollama", "openrouter", "beatapi", "axforge"})
    llm_max_output_tokens: int = 4096  # reasoning models spend part of this on hidden reasoning
    llm_reasoning_effort: Literal["low", "high", "max"] | None = (
        None  # axforge: None = provider default; beatapi: None = "low" (gateway.reasoning_effort)
    )
    llm_allow_ollama_cloud: bool = False  # cloud-tagged Ollama models are billed per token
    ollama_base_url: str = "http://localhost:11434/v1"
    openrouter_api_key: SecretStr = SecretStr("")
    mistral_api_key: SecretStr = SecretStr("")
    groq_api_key: SecretStr = SecretStr("")
    # Baseten Model APIs (promotional credit; spend cap in agent/baseten.py). Env/.env: baseten_api
    baseten_api_key: SecretStr = Field(
        default=SecretStr(""),
        validation_alias=AliasChoices("baseten_api", "BASETEN_API", "TRACEFORGE_BASETEN_API_KEY"),
    )
    # BeatAPI free-only profile (only glm-5.3-flash-free; see agent/beatapi.py). The key may be
    # set as TRACEFORGE_BEATAPI_API_KEY or plain BEATAPI_API_KEY.
    beatapi_api_key: SecretStr = Field(
        default=SecretStr(""),
        validation_alias=AliasChoices("TRACEFORGE_BEATAPI_API_KEY", "BEATAPI_API_KEY"),
    )
    # Extra owner-authorised BeatAPI accounts for the evaluation worker pool, one key per account,
    # supplied only by the owner. worker_1 uses beatapi_api_key; worker_N uses beatapi_api_key_N.
    beatapi_api_key_2: SecretStr = Field(
        default=SecretStr(""),
        validation_alias=AliasChoices("TRACEFORGE_BEATAPI_API_KEY_2", "BEATAPI_API_KEY_2"),
    )
    beatapi_api_key_3: SecretStr = Field(
        default=SecretStr(""),
        validation_alias=AliasChoices("TRACEFORGE_BEATAPI_API_KEY_3", "BEATAPI_API_KEY_3"),
    )
    beatapi_api_key_4: SecretStr = Field(
        default=SecretStr(""),
        validation_alias=AliasChoices("TRACEFORGE_BEATAPI_API_KEY_4", "BEATAPI_API_KEY_4"),
    )
    beatapi_api_key_5: SecretStr = Field(
        default=SecretStr(""),
        validation_alias=AliasChoices("TRACEFORGE_BEATAPI_API_KEY_5", "BEATAPI_API_KEY_5"),
    )
    beatapi_api_key_6: SecretStr = Field(
        default=SecretStr(""),
        validation_alias=AliasChoices("TRACEFORGE_BEATAPI_API_KEY_6", "BEATAPI_API_KEY_6"),
    )
    # Which account THIS process uses (a label, never a key): TRACEFORGE_BEATAPI_ACCOUNT.
    beatapi_account: Literal[
        "worker_1", "worker_2", "worker_3", "worker_4", "worker_5", "worker_6"
    ] = "worker_1"
    # Spacing after the previous request FINISHED, per account. Never below the 1-RPM account limit.
    beatapi_min_interval_s: float = Field(default=90.0, ge=60.0)
    # Retries of one request on 429 (honouring Retry-After) or 5xx/connection errors. 0 = the
    # original rule: the first provider failure halts this process. The evaluation pool sets it.
    beatapi_max_retries: int = Field(default=0, ge=0, le=5)
    # AxForge (only glm-5.3-flash; see agent/axforge.py). key env: AXFORGE_API_KEY
    axforge_api_key: SecretStr = Field(
        default=SecretStr(""),
        validation_alias=AliasChoices("TRACEFORGE_AXFORGE_API_KEY", "AXFORGE_API_KEY"),
    )
    # Second AxForge key (slot "2"): same model/endpoint; disabled until the owner enables it
    # (see agent/axforge.py). Which key THIS process uses: TRACEFORGE_AXFORGE_KEY_SLOT.
    axforge_api_key2: SecretStr = Field(
        default=SecretStr(""),
        validation_alias=AliasChoices("TRACEFORGE_AXFORGE_API_KEY2", "AXFORGE_API_KEY2"),
    )
    axforge_key_slot: Literal["1", "2"] = "1"
    ratings_dir: Path = Path("runs/ratings")  # usefulness ratings (P6-S03), JSON with report hash
    llm_cache_dir: Path = Path(".cache/llm")
    llm_call_log: Path = Path("runs/llm_calls.jsonl")
    llm_max_rps: float = 1.0
    llm_max_prompt_chars: int = 400_000
    manifest: str | None = None  # dataset manifest for GET /evaluation/report
    # Investigation route (POST /incidents/{id}/investigate): saved evidence bundles and datasets.
    evidence_dir: Path = Path("runs/evidence")
    datasets_dir: Path | None = None  # default: <repo>/datasets next to the manifest
    investigate_pipeline: Literal["v4", "v5"] = "v5"
    investigate_condition: Literal["L0", "G0", "L1", "G1"] = "G1"
    # Opt-in regression-aware visible validation (P5-S17); off = the injected runner is untouched.
    investigate_regression: Literal["off", "graph", "s15"] = "off"
    runs_dir: Path = Path("runs")  # saved experiment runs (TRACEFORGE_RUNS_DIR)
    # Scratch space for live end-to-end evidence runs; git-ignored under .cache by default.
    e2e_scratch_dir: Path = Field(
        default=Path(__file__).resolve().parents[2] / ".cache" / "e2e",
        validation_alias=AliasChoices("TRACEFORGE_E2E_SCRATCH_DIR", "TF_E2E_SCRATCH"),
    )
    showcase_mode: bool = False  # read-only public showcase: non-GET requests get 403
    agent_context_budget_chars: int = 12000  # D20 placeholder until the P0-S06 measured limit
    # model id -> (USD per 1M input tokens, USD per 1M output tokens), list-price equivalent
    llm_prices: dict[str, tuple[float, float]] = {}

    # GitHub intake: read-only token optional; empty allowlist means every URL is refused.
    # Entries are "owner" or "owner/repo".
    github_token: SecretStr | None = None
    github_allowed_owners: list[str] = []
    github_api_base: str = "https://api.github.com"
    github_timeout_s: float = 10.0

    # API hardening. cors_origins empty = no cross-origin access; "*" is refused in prod.
    cors_origins: list[str] = []
    max_request_bytes: int = Field(default=1_000_000, ge=1_000, le=50_000_000)
    # Optional full SQLAlchemy URL; only the serverless read-only showcase uses it (SQLite in /tmp).
    database_url_override: str = ""

    @model_validator(mode="after")
    def _check_consistency(self):
        if self.env == "prod":
            if not self.db_password.get_secret_value():
                raise ValueError("TRACEFORGE_DB_PASSWORD must be set when TRACEFORGE_ENV=prod")
            if "*" in self.cors_origins:
                raise ValueError("TRACEFORGE_CORS_ORIGINS must not contain '*' in prod")
        if not 1 <= self.db_port <= 65535:
            raise ValueError("TRACEFORGE_DB_PORT must be 1-65535")
        return self

    @property
    def database_url(self) -> URL:
        if self.database_url_override:
            return make_url(self.database_url_override)
        return URL.create(
            "postgresql+psycopg",
            username=self.db_user,
            password=self.db_password.get_secret_value(),
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
