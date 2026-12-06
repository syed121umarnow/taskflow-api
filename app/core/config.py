
from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL
import os


class Settings(BaseSettings):
    APP_NAME: str = "TaskFlow API"
    APP_VERSION: str = "1.0.0"
    APP_DESCRIPTION: str = "A task management REST API"

    ENVIRONMENT: str = "development"
    DEBUG: bool = False

    LOG_LEVEL: str = "INFO"

    # POSTGRES_HOST: str = "127.0.0.1"
    # POSTGRES_PORT: int = 5432
    # POSTGRES_DB: str = "taskflow"
    # POSTGRES_USER: str = "taskflow"
    # POSTGRES_PASSWORD: str = "taskflow-local"



    POSTGRES_HOST: str = os.getenv("POSTGRES_HOST")
    POSTGRES_PORT: int = int(os.getenv("POSTGRES_PORT") or 5432)
    POSTGRES_DB: str = os.getenv("POSTGRES_DB")
    POSTGRES_USER: str = os.getenv("POSTGRES_USER")
    POSTGRES_PASSWORD: str = os.getenv("POSTGRES_PASSWORD")



    

    @model_validator(mode="after")
    def validate_production_settings(self) -> "Settings":
        if self.ENVIRONMENT.lower() == "production":
            if self.DEBUG:
                raise ValueError("DEBUG must be false in production")
            if self.POSTGRES_HOST in {"127.0.0.1", "localhost"}:
                raise ValueError("Set POSTGRES_HOST to the production database host")
            if self.POSTGRES_PASSWORD == "taskflow-local":
                raise ValueError("Set a non-development POSTGRES_PASSWORD")

        return self

    @property
    def database_url(self) -> URL:
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.POSTGRES_USER,
            password=self.POSTGRES_PASSWORD,
            host=self.POSTGRES_HOST,
            port=self.POSTGRES_PORT,
            database=self.POSTGRES_DB,
        )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
