from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    host: str = "0.0.0.0"
    port: int = 8100
    database_path: Path = Path("data/forensics.db")
    trace_directory: Path = Path("data/traces")
    eval_dataset_path: Path = Path("data/eval_cases.json")
    openai_api_key: str = ""
    llm_provider: str = "mock"
    openai_model: str = "gpt-4o-mini"
    request_timeout_seconds: int = 120
    low_confidence_threshold: int = 3
    root_cause_score_threshold: float = 0.60

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
