from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="M3_", env_file=".env", extra="ignore")

    database_url: str = "mysql+pymysql://m3_user:m3_pass@localhost:3306/campus_m3?charset=utf8mb4"
    d_base_url: str = "http://localhost:8000"
    d_service_token: str = "dev-m3-token"
    m1_base_url: str = "http://localhost:8001"
    m1_service_token: str = "dev-m3-token"
    assign_timeout_hours: int = 24
    process_timeout_hours: int = 48
    enable_scheduler: bool = False
    scheduler_interval_seconds: int = 60
    version: str = "0.1.0"


@lru_cache
def get_settings() -> Settings:
    return Settings()
