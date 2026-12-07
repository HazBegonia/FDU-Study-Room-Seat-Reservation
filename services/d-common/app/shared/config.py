from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="D_", env_file=".env", extra="ignore")

    database_url: str = "mysql+pymysql://d_user:d_pass@localhost:3306/campus_d?charset=utf8mb4"
    service_name: str = "d-common"
    version: str = "0.1.0"
    service_tokens: str = "dev-d-token,dev-m1-token,dev-m2-token,dev-m3-token"
    session_ttl_minutes: int = 480
    seed_admin_password: str = "ChangeMe123!"
    notification_channel: str = "console"
    notification_max_attempts: int = 3
    trusted_proxy_cidrs: str = "127.0.0.1/32,::1/128,172.16.0.0/12"
    enable_scheduler: bool = False
    scheduler_interval_seconds: int = 5
    smtp_host: str = "localhost"
    smtp_port: int = 25
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = "noreply@example.invalid"
    smtp_use_tls: bool = False

    @property
    def valid_service_tokens(self) -> set[str]:
        return {item.strip() for item in self.service_tokens.split(",") if item.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
