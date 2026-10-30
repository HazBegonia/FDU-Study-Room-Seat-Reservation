from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="M1_", env_file=".env", extra="ignore")

    database_url: str = "mysql+pymysql://m1_user:m1_pass@localhost:3306/campus_m1?charset=utf8mb4"
    d_base_url: str = "http://localhost:8000"
    d_service_token: str = "dev-m1-token"
    service_tokens: str = "dev-m2-token,dev-m3-token"
    max_booking_hours: int = 4
    checkin_window_minutes: int = 15
    reminder_before_minutes: int = 15
    reminder_after_minutes: int = 10
    enable_scheduler: bool = False
    version: str = "0.1.0"

    @property
    def valid_service_tokens(self) -> set[str]:
        return {item.strip() for item in self.service_tokens.split(",") if item.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
