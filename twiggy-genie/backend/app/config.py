from pathlib import Path
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent.parent
DEFAULT_DB_PATH = BASE_DIR / "twiggy_genie.db"
_DEV_SECRET_PLACEHOLDER = "dev-insecure-secret-key-change-in-production"


class Settings(BaseSettings):
    app_name: str = "Twiggy Genie"
    app_env: str = "development"
    debug: bool = True

    database_url: str = f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"

    secret_key: str = _DEV_SECRET_PLACEHOLDER
    token_expire_hours: int = 24
    confirmation_expire_minutes: int = 5
    eval_token_rate_limit_per_minute: int = 120
    delivery_fee_paise: int = 4000
    high_value_order_threshold_paise: int = 200000
    enforce_open_hours: bool = True
    log_level: str = "INFO"

    # Groq AI Agent (supports single GROQ_API_KEY and/or comma/newline-separated GROQ_API_KEYS)
    groq_api_key: str = ""
    groq_api_keys: str = ""
    groq_key_cooldown_seconds: float = 900.0
    groq_model: str = "openai/gpt-oss-120b"
    groq_timeout_seconds: float = 30.0
    groq_max_completion_tokens: int = 700
    groq_max_retries: int = 3
    groq_input_price_per_1m: float | None = None
    groq_output_price_per_1m: float | None = None
    agent_max_iterations: int = 6
    mcp_server_url: str = "http://127.0.0.1:8000/mcp"

    def get_groq_api_keys(self) -> list[str]:
        """Return deduplicated, ordered Groq API keys from GROQ_API_KEY and GROQ_API_KEYS."""
        from app.agent.groq_pool import parse_api_keys

        return parse_api_keys(self.groq_api_key, self.groq_api_keys)

    @model_validator(mode="after")
    def _validate_production_security(self) -> "Settings":
        if self.app_env.strip().lower() == "production":
            if self.debug:
                raise ValueError(
                    "Invalid production configuration: DEBUG must be false when APP_ENV=production."
                )
            key = (self.secret_key or "").strip()
            if not key or key == _DEV_SECRET_PLACEHOLDER:
                raise ValueError(
                    "Invalid production configuration: SECRET_KEY must be explicitly set to a strong value (not blank or development placeholder)."
                )
            if len(key) < 32:
                raise ValueError(
                    "Invalid production configuration: SECRET_KEY must be at least 32 characters long."
                )
        return self

    model_config = SettingsConfigDict(
        env_file=(str(BASE_DIR / ".env"), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )


settings = Settings()
