"""
API Gateway Configuration
"""
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """API Gateway settings"""
    
    # Service URLs
    INGESTION_SERVICE_URL: str = "http://localhost:8001"
    SERVING_SERVICE_URL: str = "http://localhost:8002"
    
    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # Rate Limiting
    RATE_LIMIT_REQUESTS: int = 100  # requests per window
    RATE_LIMIT_WINDOW: int = 60  # seconds
    
    # JWT
    SECRET_KEY: str = "your-secret-key-here"
    ALGORITHM: str = "HS256"
    
    # Gateway
    PORT: int = 8000
    PROJECT_NAME: str = "Fleet Monitor API Gateway"
    
    # Timeouts
    SERVICE_TIMEOUT: float = 30.0  # seconds
    HEALTH_CHECK_TIMEOUT: float = 2.0  # seconds
    
    class Config:
        env_file = ".env"


settings = Settings()

