from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "HomeServiceDispatch"
    VERSION: str = "1.0.0"
    DEBUG: bool = True

    DATABASE_URL: str = "sqlite:///./home_service.db"

    REDIS_URL: str = "redis://localhost:6379/0"

    SECRET_KEY: str = "your-secret-key-here"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    SLA_ACCEPT_TIMEOUT_MINUTES: int = 30
    SLA_ARRIVE_TIMEOUT_MINUTES: int = 60

    DISPATCH_DISTANCE_WEIGHT: float = 0.35
    DISPATCH_SKILL_WEIGHT: float = 0.30
    DISPATCH_LOAD_WEIGHT: float = 0.20
    DISPATCH_DETOUR_WEIGHT: float = 0.15

    PLATFORM_COMMISSION_RATE: float = 0.15

    MAX_ORDER_PER_DAY: int = 8


settings = Settings()
