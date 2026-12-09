from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "FlowForge API"
    database_url: str = "postgresql+psycopg://flowforge:flowforge_dev@localhost:5432/flowforge"
    api_v1_prefix: str = "/api/v1"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
