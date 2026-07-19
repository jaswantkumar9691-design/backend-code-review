from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str = "sqlite:///./codereview.db"

    SECRET_KEY: str = "dev-secret-change-me"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"

    MAX_UPLOAD_MB: int = 5
    MAX_FILES_PER_SUBMISSION: int = 10

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
