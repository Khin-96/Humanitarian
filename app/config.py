from pydantic_settings import BaseSettings
from functools import lru_cache
from typing import List
import os


class Settings(BaseSettings):
    # Database
    database_url: str = "postgresql://postgres:password@localhost:5432/humanitarian_db"
    postgres_user: str = "postgres"
    postgres_password: str = "password"
    postgres_db: str = "humanitarian_db"
    postgres_host: str = "localhost"
    postgres_port: int = 5432

    # API Keys
    acled_api_key: str = ""
    acled_email: str = ""
    hdx_api_key: str = ""

    # WorldPop
    worldpop_data_path: str = "./data/worldpop"

    # Application
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    debug: bool = True
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000,http://localhost:8000,http://127.0.0.1:8000"

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",")]

    @property
    def sync_database_url(self) -> str:
        return self.database_url

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
