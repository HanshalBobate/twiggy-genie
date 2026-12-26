from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent.parent
DEFAULT_DB_PATH = BASE_DIR / "twiggy_genie.db"


class Settings(BaseSettings):
    app_name: str = "Twiggy Genie"
    app_env: str = "development"
    debug: bool = True

    database_url: str = f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"

    secret_key: str = "dev-insecure-secret-key-change-in-production"
    token_expire_hours: int = 24
    confirmation_expire_minutes: int = 5
    eval_token_rate_limit_per_minute: int = 120
    delivery_fee_paise: int = 4000
    high_value_order_threshold_paise: int = 200000
    enforce_open_hours: bool = True
    log_level: str = "INFO"

    # Groq AI Agent
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    groq_timeout_seconds: float = 30.0
    groq_max_completion_tokens: int = 700
    groq_max_retries: int = 3
    groq_input_price_per_1m: float | None = None
    groq_output_price_per_1m: float | None = None
    agent_max_iterations: int = 6
    mcp_server_url: str = "http://127.0.0.1:8000/mcp"

    model_config = SettingsConfigDict(
        env_file=(str(BASE_DIR / ".env"), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
