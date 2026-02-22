"""
Pytest configuration and fixtures for serving layer tests
"""
import pytest
import pytest_asyncio
import asyncio
import sys
from pathlib import Path
import asyncpg
from redis import asyncio as aioredis
from redis.exceptions import RedisError

# Add app to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.config import settings


@pytest_asyncio.fixture
async def db_conn():
    """
    Database connection fixture (function scope)
    Creates a fresh connection for each test in the test's own event loop
    This avoids the "Future attached to a different loop" error
    """
    try:
        conn = await asyncpg.connect(settings.database_url)
    except Exception as exc:
        pytest.skip(f"Postgres not available for integration tests: {exc}")
    yield conn
    await conn.close()


@pytest_asyncio.fixture
async def db_pool():
    """
    Database connection pool fixture (function scope)
    Creates a new pool for each test to avoid event loop issues
    """
    try:
        pool = await asyncpg.create_pool(
            settings.database_url,
            min_size=2,
            max_size=5,
            command_timeout=60
        )
    except Exception as exc:
        pytest.skip(f"Postgres pool not available for integration tests: {exc}")
    yield pool
    await pool.close()


@pytest_asyncio.fixture
async def redis_client():
    """
    Redis client fixture (function scope)
    Creates a new client for each test to avoid event loop issues
    """
    client = aioredis.from_url(
        settings.redis_url,
        encoding="utf-8",
        decode_responses=True,
        max_connections=10
    )
    try:
        await client.ping()
    except (RedisError, OSError, PermissionError) as exc:
        await client.aclose()
        pytest.skip(f"Redis not available for integration tests: {exc}")
    yield client
    await client.aclose()
