"""
Configuration for Ingestion Service
"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings"""
    
    # Service Info
    service_name: str = "ingestion-service"
    service_version: str = "1.0.0"
    
    # API Settings
    api_host: str = "0.0.0.0"
    api_port: int = 8001
    
    # Database Settings
    db_host: str = "localhost"
    db_port: int = 5432
    db_user: str = "fleet_user"
    db_password: str = "fleet_password"
    db_name: str = "fleet_monitor"
    
    # Redis Settings
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    
    # ARQ Settings
    arq_queue_name: str = "telemetry_queue"
    
    # API Keys (for authentication)
    valid_api_keys: str = "fleet_delhi_jaipur_key,fleet_mumbai_pune_key,fleet_bangalore_chennai_key,fleet_hyderabad_vijayawada_key"
    
    model_config = SettingsConfigDict(
        env_file="../../.env",  # Use root .env file
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"  # Ignore extra fields from shared .env
    )
    
    @property
    def database_url(self) -> str:
        """PostgreSQL connection string"""
        return f"postgresql://{self.db_user}:{self.db_password}@{self.db_host}:{self.db_port}/{self.db_name}"
    
    @property
    def redis_url(self) -> str:
        """Redis connection string"""
        return f"redis://{self.redis_host}:{self.redis_port}/{self.redis_db}"
    
    @property
    def api_keys_list(self) -> list[str]:
        """List of valid API keys"""
        return [key.strip() for key in self.valid_api_keys.split(",")]


# Global settings instance
settings = Settings()

