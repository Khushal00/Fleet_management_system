"""
Redis connection management

Provides:
- Async Redis client with connection pooling
- Pub/Sub support for real-time updates
- Health check functionality
- Graceful shutdown
"""
import redis.asyncio as redis
from typing import Optional
from app.config import settings


# Global Redis client instance
_redis_client: Optional[redis.Redis] = None


async def get_redis() -> redis.Redis:
    """
    Get or create the Redis client (singleton pattern)
    
    Returns:
        redis.Redis: Async Redis client
        
    Raises:
        Exception: If connection fails
    """
    global _redis_client
    
    if _redis_client is None:
        print(f"🔧 Creating Redis connection...")
        print(f"   Host: {settings.redis_host}:{settings.redis_port}")
        print(f"   Database: {settings.redis_db}")
        print(f"   Pool size: {settings.redis_pool_max_connections}")
        
        try:
            _redis_client = redis.Redis(
                host=settings.redis_host,
                port=settings.redis_port,
                db=settings.redis_db,
                decode_responses=True,  # Auto-decode bytes to strings
                max_connections=settings.redis_pool_max_connections,
                socket_keepalive=True,
                socket_connect_timeout=5,
                retry_on_timeout=True,
            )
            
            # Test connection
            await _redis_client.ping()
            
            print(f"✅ Redis connection created successfully")
            
        except Exception as e:
            print(f"❌ Failed to create Redis connection: {e}")
            raise
    
    return _redis_client


async def close_redis():
    """
    Close the Redis connection gracefully
    """
    global _redis_client
    
    if _redis_client is not None:
        print("🔧 Closing Redis connection...")
        await _redis_client.close()
        _redis_client = None
        print("✅ Redis connection closed")


async def get_pubsub():
    """
    Get a Redis Pub/Sub client for real-time updates
    
    Returns:
        redis.client.PubSub: Pub/Sub client
    """
    client = await get_redis()
    return client.pubsub()


async def check_redis_health() -> dict:
    """
    Check Redis health and return status
    
    Returns:
        dict: Health status with connection info
    """
    try:
        client = await get_redis()
        
        # Test ping
        await client.ping()
        
        # Get server info
        info = await client.info('server')
        
        return {
            "status": "healthy",
            "connected": True,
            "redis_version": info.get('redis_version'),
            "uptime_seconds": info.get('uptime_in_seconds'),
        }
        
    except Exception as e:
        return {
            "status": "unhealthy",
            "connected": False,
            "error": str(e)
        }

