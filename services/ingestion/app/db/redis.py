"""
Redis connection pool management
"""
import redis.asyncio as redis
from typing import Optional
from app.config import settings


class RedisCache:
    """Redis connection pool manager"""

    def __init__(self):
        self.redis: Optional[redis.Redis] = None

    async def connect(self):
        """Create Redis connection pool"""
        if self.redis is None:
            print(f"🔌 Connecting to Redis at {settings.redis_host}:{settings.redis_port}...")
            self.redis = await redis.from_url(
                settings.redis_url,
                encoding="utf-8",
                decode_responses=True
            )
            print("✅ Redis connection pool created")

    async def disconnect(self):
        """Close Redis connection"""
        if self.redis is not None:
            await self.redis.close()
            self.redis = None
            print("🔌 Redis connection closed")

    # Generic operations (infrastructure - not business logic)

    async def set(self, key: str, value: str, ex: int = None):
        """Set a key-value pair with optional expiration"""
        await self.redis.set(key, value, ex=ex)

    async def get(self, key: str) -> str:
        """Get a value by key"""
        return await self.redis.get(key)

    async def hset(self, key: str, mapping: dict):
        """Set a hash (multiple field-value pairs)"""
        await self.redis.hset(key, mapping=mapping)

    async def hgetall(self, key: str) -> dict:
        """Get all fields and values from a hash"""
        return await self.redis.hgetall(key)

    async def delete(self, key: str):
        """Delete a key"""
        await self.redis.delete(key)

    async def exists(self, key: str) -> bool:
        """Check if a key exists"""
        result = await self.redis.exists(key)
        return result > 0

    async def expire(self, key: str, seconds: int):
        """Set expiration time for a key"""
        await self.redis.expire(key, seconds)

    async def ping(self) -> bool:
        """Check if Redis is alive"""
        try:
            return await self.redis.ping()
        except Exception:
            return False

    async def publish(self, channel: str, message: str) -> int:
        """
        Publish a message to a Redis Pub/Sub channel

        Args:
            channel: Channel name
            message: Message to publish (usually JSON string)

        Returns:
            Number of subscribers that received the message
        """
        return await self.redis.publish(channel, message)

    # Business-specific helper methods for vehicle telemetry

    async def set_vehicle_state(self, vehicle_id: str, state_data: dict, ttl: int = 30):
        """
        Set vehicle live state in Redis
        Key pattern: vehicle:{vehicle_id}:state
        TTL: 30 seconds (if no update, vehicle is considered offline)
        """
        key = f"vehicle:{vehicle_id}:state"
        await self.redis.hset(key, mapping=state_data)
        await self.redis.expire(key, ttl)

    async def get_vehicle_state(self, vehicle_id: str) -> dict:
        """Get vehicle live state from Redis"""
        key = f"vehicle:{vehicle_id}:state"
        return await self.redis.hgetall(key)

    async def cache_vehicle_auth(self, api_key_hash: str, vehicle_id: str, ttl: int = 300):
        """
        Cache vehicle authentication to avoid DB hits
        Key pattern: vehicle:auth:{api_key_hash}
        TTL: 5 minutes
        """
        key = f"vehicle:auth:{api_key_hash}"
        await self.redis.set(key, vehicle_id, ex=ttl)

    async def get_cached_vehicle_id(self, api_key_hash: str) -> Optional[str]:
        """Get cached vehicle ID from API key hash"""
        key = f"vehicle:auth:{api_key_hash}"
        return await self.redis.get(key)

    async def check_alert_dedup(self, vehicle_id: str, alert_type: str) -> bool:
        """
        Check if alert was recently triggered (deduplication)
        Returns True if alert exists (should be deduplicated)
        """
        key = f"alert:{vehicle_id}:{alert_type}"
        return await self.redis.exists(key)

    async def set_alert_dedup(self, vehicle_id: str, alert_type: str, ttl: int = 300):
        """
        Set alert deduplication key
        TTL: 5 minutes (configurable per alert type)
        """
        key = f"alert:{vehicle_id}:{alert_type}"
        await self.redis.set(key, "1", ex=ttl)


# Global Redis instance
cache = RedisCache()

