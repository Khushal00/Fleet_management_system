"""
Configuration for Serving API Service

Uses Pydantic Settings for type-safe configuration management.
Loads settings from .env file in the service directory.
"""
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""
    
    # Service Info
    service_name: str = "serving-api"
    service_version: str = "1.0.0"
    
    # API Settings
    api_host: str = "0.0.0.0"
    api_port: int = 8002
    api_v1_prefix: str = "/api/v1"
    
    # Database Settings (TimescaleDB + PostGIS)
    db_host: str = "localhost"
    db_port: int = 5432
    db_user: str = "fleet_user"
    db_password: str = "fleet_password"
    db_name: str = "fleet_monitor"
    
    # Redis Settings
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    
    # JWT Settings
    secret_key: str = "dev-secret-key-change-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7
    
    # CORS Settings
    cors_origins: str = "http://localhost:3000,http://localhost:8080"
    
    # Pagination
    default_page_size: int = 20
    max_page_size: int = 100
    
    # Cache TTL (seconds)
    cache_ttl_vehicle_location: int = 30
    cache_ttl_fleet_summary: int = 60
    cache_ttl_query_result: int = 120
    cache_ttl_analytics: int = 300
    
    # Database Connection Pool
    db_pool_min_size: int = 10
    db_pool_max_size: int = 50
    
    # Redis Connection Pool
    redis_pool_max_connections: int = 50
    
    # Logging
    log_level: str = "INFO"
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )
    
    @property
    def database_url(self) -> str:
        """PostgreSQL connection string for asyncpg"""
        return f"postgresql://{self.db_user}:{self.db_password}@{self.db_host}:{self.db_port}/{self.db_name}"
    
    @property
    def redis_url(self) -> str:
        """Redis connection string"""
        return f"redis://{self.redis_host}:{self.redis_port}/{self.redis_db}"
    
    @property
    def cors_origins_list(self) -> List[str]:
        """List of allowed CORS origins"""
        return [origin.strip() for origin in self.cors_origins.split(",")]


# Global settings instance
settings = Settings()

