import re
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DEBUG: bool
    SERVICE_NAME: str = "auth_service"   # identity of this process (the Celery worker overrides it), not configuration
    LOG_DIR: str = "logs"

    DATABASE_URL: str          # postgresql+asyncpg://user:pass@host:5432/db
    REDIS_URL: str

    JWT_SECRET_KEY: str        # shared with blog_service / api_gateway
    JWT_ALGORITHM: str
    JWT_ISSUER: str            # must be identical in api_gateway
    JWT_AUDIENCE: str          # must be identical in api_gateway
    ACCESS_TOKEN_LIFETIME: int   # minutes
    REFRESH_TOKEN_LIFETIME: int  # days
    CSRF_SECRET_KEY: str

    EMAIL_HOST: str
    EMAIL_PORT: int
    EMAIL_HOST_USER: str
    EMAIL_HOST_PASSWORD: str
    EMAIL_FROM: str
    EMAIL_USE_TLS: bool   # STARTTLS
    EMAIL_USE_SSL: bool   # implicit SSL (port 465)

    CELERY_BROKER_URL: str | None = None    # optional; default = same Redis as REDIS_URL, database 1
    CELERY_TASK_ALWAYS_EAGER: bool = False  # True = run tasks inline (tests only)

    AUTH_PUBLIC_URL: str       # base URL used in e-mail links
    CORS_ORIGINS: str

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def celery_broker_url(self) -> str:
        if self.CELERY_BROKER_URL:
            return self.CELERY_BROKER_URL
        return re.sub(r"/\d+$", "", self.REDIS_URL.rstrip("/")) + "/1"  # same Redis, database 1

    @property
    def mail_from(self) -> str:
        return self.EMAIL_FROM or self.EMAIL_HOST_USER


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
