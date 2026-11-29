from ipaddress import IPv4Network, IPv6Network
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    # Application Settings (CI/CD Pipeline Validation Comment)
    RELEASE_ID: str = "local"
    APP_NAME: str = "TodoSphere API"
    API_V1_STR: str = "/api/v1"
    DEBUG: bool = False

    APP_ENV: Literal["local", "public", "test"] = "local"
    JWT_ACCESS_SECRET: str = Field(repr=False)
    JWT_REFRESH_SECRET: str = Field(repr=False)
    JWT_ALGORITHM: Literal["HS256"] = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=15, gt=0, le=30)
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(default=7, gt=0, le=30)

    DATABASE_URL: str = Field(repr=False)
    TRUSTED_PROXY_CIDRS: list[IPv4Network | IPv6Network] = []
    REDIS_URL: str = "redis://redis:6379/0"

    # CORS Configuration
    # Safe fallback for development
    CORS_ORIGINS: list[str] = [
        "http://localhost:8080",
        "http://127.0.0.1:8080",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    # Storage Settings
    STORAGE_PROVIDER: Literal["local", "s3"] = "local"
    UPLOAD_DIR: str = "/app/uploads"
    S3_BUCKET_NAME: str = "todosphere-attachments"
    S3_ACCESS_KEY: str = ""
    S3_SECRET_KEY: str = Field(default="", repr=False)
    S3_ENDPOINT_URL: str = ""
    S3_REGION: str = "us-east-1"

    @model_validator(mode="after")
    def validate_signing_keys(self) -> "Settings":
        keys = (self.JWT_ACCESS_SECRET, self.JWT_REFRESH_SECRET)
        if keys[0] == keys[1]:
            raise ValueError("JWT signing keys must be distinct")
        for key in keys:
            if (
                len(key.encode()) < 32
                or len(set(key)) < 12
                or any(
                    word in key.lower()
                    for word in ("placeholder", "changeme", "super_secret", "example")
                )
            ):
                raise ValueError("JWT signing keys must be independently generated")
        if not self.DATABASE_URL.startswith("postgresql+asyncpg://"):
            raise ValueError("DATABASE_URL must be a PostgreSQL asyncpg URL")
        if self.APP_ENV == "public" and (
            self.DEBUG
            or not self.CORS_ORIGINS
            or any(not origin.startswith("https://") for origin in self.CORS_ORIGINS)
        ):
            raise ValueError(
                "Public mode requires explicit HTTPS origins and disables debug"
            )
        return self


settings = Settings()
