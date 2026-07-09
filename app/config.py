"""Centralized configuration loaded from environment / .env."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

load_dotenv()


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="DOCPULSE_",
        env_file=".env",
        extra="ignore",
        populate_by_name=True,
    )

    # Database: Postgres when database_url is set, else SQLite file
    database_url: str | None = None

    # Paths
    data_dir: Path = Path("data")
    cache_dir: Path = Path("data/cache")
    docs_dir: Path = Path("data/docs")
    models_dir: Path = Path("data/models")
    digests_dir: Path = Path("data/digests")
    db_path: Path = Path("data/warehouse.db")
    box_office_cache: Path = Path("data/cache/daily_box_office.csv")

    # MLflow (local file store by default; Docker MLflow on :5001 optional)
    mlflow_tracking_uri: str = "./mlruns"
    mlflow_experiment: str = "docpulse-anomaly"

    # Anomaly
    anomaly_threshold: float = 0.7
    anomaly_inject_rate: float = 0.12

    # Digest / email (SMTP optional — HTML digest always written)
    digest_to: str | None = None
    digest_from: str = "docpulse@localhost"
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None

    # Optional daily scheduler inside API process
    enable_scheduler: bool = False
    scheduler_hour: int = 8
    scheduler_minute: int = 0

    # API / UI
    api_url: str | None = None

    @property
    def uses_postgres(self) -> bool:
        return bool(self.database_url)

    @property
    def smtp_configured(self) -> bool:
        return bool(self.smtp_host and self.digest_to)

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.docs_dir.mkdir(parents=True, exist_ok=True)
        self.models_dir.mkdir(parents=True, exist_ok=True)
        self.digests_dir.mkdir(parents=True, exist_ok=True)
        if not self.uses_postgres:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()
