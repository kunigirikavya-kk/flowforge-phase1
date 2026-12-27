from pydantic_settings import BaseSettings, SettingsConfigDict


def normalize_database_url(url: str) -> str:
    """Accept the URL shapes providers hand us (postgres://, postgresql://) and
    map them to the psycopg 3 dialect the app installs."""
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg://", 1)
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url


class Settings(BaseSettings):
    app_name: str = "FlowForge API"
    database_url: str = "postgresql+psycopg://flowforge:flowforge_dev@localhost:5432/flowforge"
    api_v1_prefix: str = "/api/v1"
    jwt_secret_key: str = "development-only-change-me"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15
    refresh_token_days: int = 14
    refresh_cookie_secure: bool = False  # Enable when serving over HTTPS.
    frontend_url: str = "http://localhost:5173"
    # "sync" runs the executor inside the API request; "celery" persists a queued
    # execution and lets the worker finish it. Both write the same execution state.
    execution_backend: str = "sync"
    redis_url: str = "redis://localhost:6379/0"
    smtp_host: str | None = None
    smtp_port: int = 1025
    smtp_sender: str = "no-reply@flowforge.local"
    smtp_starttls: bool = False
    smtp_username: str | None = None
    smtp_password: str | None = None
    # Vite may use 5174 when 5173 is already occupied. Keep the default
    # allowlist limited to explicit local development origins.
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
    ]

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.database_url = normalize_database_url(self.database_url)
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
