"""
Tests for Redis connection and functionality
"""
import pytest


@pytest.mark.asyncio
async def test_redis_connection(redis_client):
    """Test basic Redis connection"""
    result = await redis_client.ping()
    assert result is True


@pytest.mark.asyncio
async def test_redis_set_get(redis_client):
    """Test Redis set and get operations"""
    await redis_client.set('test_key', 'test_value')
    value = await redis_client.get('test_key')
    assert value == 'test_value'
    
    # Cleanup
    await redis_client.delete('test_key')


@pytest.mark.asyncio
async def test_redis_hash(redis_client):
    """Test Redis hash operations"""
    await redis_client.hset('test_hash', 'field1', 'value1')
    await redis_client.hset('test_hash', 'field2', 'value2')
    
    value1 = await redis_client.hget('test_hash', 'field1')
    value2 = await redis_client.hget('test_hash', 'field2')
    
    assert value1 == 'value1'
    assert value2 == 'value2'
    
    # Cleanup
    await redis_client.delete('test_hash')


@pytest.mark.asyncio
async def test_redis_ttl(redis_client):
    """Test Redis TTL (expiration)"""
    await redis_client.setex('test_ttl_key', 5, 'test_value')
    ttl = await redis_client.ttl('test_ttl_key')
    
    assert ttl > 0
    assert ttl <= 5
    
    # Cleanup
    await redis_client.delete('test_ttl_key')


@pytest.mark.asyncio
async def test_redis_vehicle_state_cache(redis_client):
    """Test caching vehicle state (simulating real usage)"""
    vehicle_id = 'VH-TEST-001'
    key = f'vehicle:{vehicle_id}:state'
    
    # Set vehicle state
    await redis_client.hset(key, mapping={
        'latitude': '28.7041',
        'longitude': '77.1025',
        'speed_kmh': '65.5',
        'fuel_pct': '75.0',
        'timestamp': '2024-01-15T10:30:00'
    })
    
    # Set TTL
    await redis_client.expire(key, 30)
    
    # Get vehicle state
    state = await redis_client.hgetall(key)
    
    assert state['latitude'] == '28.7041'
    assert state['longitude'] == '77.1025'
    assert state['speed_kmh'] == '65.5'
    
    # Cleanup
    await redis_client.delete(key)


@pytest.mark.asyncio
async def test_redis_info(redis_client):
    """Test Redis server info"""
    info = await redis_client.info('server')
    
    assert 'redis_version' in info
    print(f"\n✅ Redis version: {info['redis_version']}")

