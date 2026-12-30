from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql://civic:civic@localhost:5433/civicrag"
    embedder: str = "fastembed"  # "hash" is for tests only
    anthropic_api_key: str | None = None  
    llm_model: str = "claude-haiku-5-5"


settings = Settings()
