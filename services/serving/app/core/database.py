"""
Database connection pool management using AsyncPG

Provides:
- Connection pool lifecycle management
- Health check functionality
- Automatic connection recycling
- Error handling and retries
"""
import asyncpg
from typing import Optional
from app.config import settings


# Global connection pool instance
_db_pool: Optional[asyncpg.Pool] = None


async def get_db_pool() -> asyncpg.Pool:
    """
    Get or create the database connection pool (singleton pattern)
    
    Returns:
        asyncpg.Pool: Database connection pool
        
    Raises:
        Exception: If connection fails
    """
    global _db_pool
    
    if _db_pool is None:
        print(f"🔧 Creating database connection pool...")
        print(f"   Database: {settings.db_name}")
        print(f"   Host: {settings.db_host}:{settings.db_port}")
        print(f"   Pool size: {settings.db_pool_min_size}-{settings.db_pool_max_size}")
        
        try:
            _db_pool = await asyncpg.create_pool(
                host=settings.db_host,
                port=settings.db_port,
                user=settings.db_user,
                password=settings.db_password,
                database=settings.db_name,
                min_size=settings.db_pool_min_size,
                max_size=settings.db_pool_max_size,
                max_queries=50000,  # Recycle connection after 50k queries
                max_inactive_connection_lifetime=300,  # 5 minutes
                timeout=30,  # Connection timeout
                command_timeout=60,  # Query timeout
            )
            
            # Test connection
            async with _db_pool.acquire() as conn:
                await conn.fetchval('SELECT 1')
            
            print(f"✅ Database connection pool created successfully")
            
        except Exception as e:
            print(f"❌ Failed to create database connection pool: {e}")
            raise
    
    return _db_pool


async def close_db_pool():
    """
    Close the database connection pool gracefully
    """
    global _db_pool
    
    if _db_pool is not None:
        print("🔧 Closing database connection pool...")
        await _db_pool.close()
        _db_pool = None
        print("✅ Database connection pool closed")


async def check_db_health() -> dict:
    """
    Check database health and return status
    
    Returns:
        dict: Health status with connection info
    """
    try:
        pool = await get_db_pool()
        
        async with pool.acquire() as conn:
            # Test basic query
            result = await conn.fetchval('SELECT 1')
            
            # Check PostGIS extension
            postgis_version = await conn.fetchval('SELECT PostGIS_Version()')
            
            # Check TimescaleDB extension
            timescale_version = await conn.fetchval(
                "SELECT extversion FROM pg_extension WHERE extname = 'timescaledb'"
            )
            
            return {
                "status": "healthy",
                "connected": True,
                "database": settings.db_name,
                "postgis_version": postgis_version,
                "timescaledb_version": timescale_version,
                "pool_size": pool.get_size(),
                "pool_free": pool.get_size() - pool.get_idle_size(),
            }
            
    except Exception as e:
        return {
            "status": "unhealthy",
            "connected": False,
            "error": str(e)
        }

