"""
ARQ Worker Settings

Responsibility:
- Configure ARQ worker behavior
- Register job functions
- Set concurrency and timeouts
"""
from arq import cron
from arq.connections import RedisSettings
from app.config import settings
from app.workers.telemetry_worker import (
    process_telemetry,
    startup,
    shutdown
)


class WorkerSettings:
    """
    ARQ Worker Configuration
    
    This class configures how ARQ workers behave:
    - Which functions to execute
    - Redis connection settings
    - Concurrency limits
    - Job timeouts
    - Retry behavior
    """
    
    # Redis connection settings
    redis_settings = RedisSettings(
        host=settings.redis_host,
        port=settings.redis_port,
        database=settings.redis_db
    )
    
    # Job functions to register
    functions = [process_telemetry]
    
    # Worker lifecycle hooks
    on_startup = startup
    on_shutdown = shutdown
    
    # Queue name
    queue_name = settings.arq_queue_name
    
    # Concurrency settings
    max_jobs = 10  # Maximum concurrent jobs per worker
    job_timeout = 30  # Job timeout in seconds
    
    # Retry settings
    max_tries = 3  # Retry failed jobs up to 3 times
    
    # Health check interval
    health_check_interval = 60  # Check worker health every 60 seconds
    
    # Keep job results for debugging
    keep_result = 3600  # Keep results for 1 hour

