"""
Test script to verify Phase 1 (Foundation) and Phase 2 (Data Models)
Tests Redis and TimescaleDB connections and Pydantic models
"""
import asyncio
import sys
from datetime import datetime
from pathlib import Path

# Add app to path
sys.path.insert(0, str(Path(__file__).parent))

from app.db.redis import cache
from app.db.timescale import db
from app.models import (
    TelemetryPayload,
    LocationData,
    VehicleStateData,
    TelemetryResponse,
    HealthResponse,
    ErrorResponse
)
from app.config import settings


async def test_redis_connection():
    """Test Redis connection and basic operations"""
    print("\n" + "="*60)
    print("🧪 Testing Redis Connection")
    print("="*60)
    
    try:
        # Connect to Redis
        await cache.connect()
        
        # Test ping
        is_alive = await cache.ping()
        print(f"✅ Redis ping: {is_alive}")
        
        # Test basic set/get
        test_key = "test:foundation"
        test_value = "foundation_test_value"
        await cache.set(test_key, test_value, ex=60)
        retrieved = await cache.get(test_key)
        assert retrieved == test_value, "Set/Get failed"
        print(f"✅ Basic set/get: {retrieved}")
        
        # Test hash operations
        hash_key = "test:hash"
        hash_data = {"field1": "value1", "field2": "value2"}
        await cache.hset(hash_key, hash_data)
        retrieved_hash = await cache.hgetall(hash_key)
        assert retrieved_hash == hash_data, "Hash operations failed"
        print(f"✅ Hash operations: {retrieved_hash}")
        
        # Test vehicle state operations
        vehicle_id = "test_vehicle_123"
        state_data = {
            "lat": "28.7041",
            "lng": "77.1025",
            "speed_kmh": "45.5",
            "fuel_pct": "75.0",
            "timestamp": datetime.utcnow().isoformat()
        }
        await cache.set_vehicle_state(vehicle_id, state_data, ttl=30)
        retrieved_state = await cache.get_vehicle_state(vehicle_id)
        print(f"✅ Vehicle state operations: {len(retrieved_state)} fields")
        
        # Test auth caching
        api_key_hash = "test_hash_123"
        await cache.cache_vehicle_auth(api_key_hash, vehicle_id, ttl=300)
        cached_vehicle_id = await cache.get_cached_vehicle_id(api_key_hash)
        assert cached_vehicle_id == vehicle_id, "Auth caching failed"
        print(f"✅ Auth caching: {cached_vehicle_id}")
        
        # Test alert deduplication
        alert_type = "engine_overheat"
        # Clean up any existing alert key first
        alert_key = f"alert:{vehicle_id}:{alert_type}"
        await cache.delete(alert_key)

        exists_before = await cache.check_alert_dedup(vehicle_id, alert_type)
        await cache.set_alert_dedup(vehicle_id, alert_type, ttl=300)
        exists_after = await cache.check_alert_dedup(vehicle_id, alert_type)
        assert exists_before == False and exists_after == True, f"Alert dedup failed: before={exists_before}, after={exists_after}"
        print(f"✅ Alert deduplication: before={exists_before}, after={exists_after}")
        
        # Cleanup
        await cache.delete(test_key)
        await cache.delete(hash_key)
        
        print("\n✅ All Redis tests passed!")
        return True
        
    except Exception as e:
        print(f"\n❌ Redis test failed: {e}")
        return False


async def test_timescale_connection():
    """Test TimescaleDB connection"""
    print("\n" + "="*60)
    print("🧪 Testing TimescaleDB Connection")
    print("="*60)
    
    try:
        # Connect to database
        await db.connect()
        
        # Test basic query
        result = await db.fetchval("SELECT 1")
        assert result == 1, "Basic query failed"
        print(f"✅ Basic query: SELECT 1 = {result}")
        
        # Test version query
        version = await db.fetchval("SELECT version()")
        print(f"✅ PostgreSQL version: {version[:50]}...")
        
        # Check if TimescaleDB extension is available
        timescale_check = await db.fetchval(
            "SELECT COUNT(*) FROM pg_extension WHERE extname = 'timescaledb'"
        )
        if timescale_check > 0:
            print("✅ TimescaleDB extension is installed")
        else:
            print("⚠️  TimescaleDB extension not found (will be installed during schema setup)")
        
        print("\n✅ All TimescaleDB tests passed!")
        return True
        
    except Exception as e:
        print(f"\n❌ TimescaleDB test failed: {e}")
        return False


def test_pydantic_models():
    """Test Pydantic models validation"""
    print("\n" + "="*60)
    print("🧪 Testing Pydantic Models")
    print("="*60)
    
    try:
        # Test LocationData
        location = LocationData(latitude=28.7041, longitude=77.1025)
        print(f"✅ LocationData: {location.latitude}, {location.longitude}")
        
        # Test VehicleStateData
        vehicle_state = VehicleStateData(
            speed_kmh=45.5,
            fuel_pct=75.0,
            engine_temp_celsius=85.5,
            battery_voltage=12.6,
            odometer_km=15000.0,
            is_moving=True,
            engine_on=True
        )
        print(f"✅ VehicleStateData: speed={vehicle_state.speed_kmh} km/h")
        
        # Test TelemetryPayload
        telemetry = TelemetryPayload(
            timestamp=datetime.utcnow(),
            vehicle_id="vehicle_123",
            fleet_id="fleet_456",
            location=location,
            vehicle_state=vehicle_state,
            api_key="test_api_key"
        )
        print(f"✅ TelemetryPayload: vehicle={telemetry.vehicle_id}, fleet={telemetry.fleet_id}")
        
        # Test TelemetryResponse
        response = TelemetryResponse(
            status="success",
            message="Telemetry received",
            vehicle_id="vehicle_123",
            timestamp=datetime.utcnow()
        )
        print(f"✅ TelemetryResponse: {response.status}")
        
        # Test HealthResponse
        health = HealthResponse(
            status="healthy",
            service="ingestion-service",
            version="1.0.0",
            timestamp=datetime.utcnow(),
            dependencies={"redis": "connected", "timescaledb": "connected"}
        )
        print(f"✅ HealthResponse: {health.status}, deps={len(health.dependencies)}")
        
        # Test ErrorResponse
        error = ErrorResponse(
            status="error",
            message="Invalid payload",
            detail="Missing required field"
        )
        print(f"✅ ErrorResponse: {error.status}")
        
        print("\n✅ All Pydantic model tests passed!")
        return True
        
    except Exception as e:
        print(f"\n❌ Pydantic model test failed: {e}")
        return False


async def main():
    """Run all foundation tests"""
    print("\n" + "="*60)
    print("🚀 PHASE 1 & 2 FOUNDATION TESTS")
    print("="*60)
    print(f"Service: {settings.service_name}")
    print(f"Version: {settings.service_version}")
    print(f"Redis: {settings.redis_host}:{settings.redis_port}")
    print(f"Database: {settings.db_host}:{settings.db_port}/{settings.db_name}")
    
    results = []
    
    # Test Pydantic models (no async needed)
    results.append(("Pydantic Models", test_pydantic_models()))
    
    # Test Redis
    results.append(("Redis", await test_redis_connection()))
    
    # Test TimescaleDB
    results.append(("TimescaleDB", await test_timescale_connection()))
    
    # Cleanup connections
    await cache.disconnect()
    await db.disconnect()
    
    # Summary
    print("\n" + "="*60)
    print("📊 TEST SUMMARY")
    print("="*60)
    for name, passed in results:
        status = "✅ PASSED" if passed else "❌ FAILED"
        print(f"{name:20s}: {status}")
    
    all_passed = all(result[1] for result in results)
    if all_passed:
        print("\n🎉 All foundation tests passed! Ready for ingestion layer.")
        return 0
    else:
        print("\n❌ Some tests failed. Please fix before proceeding.")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)

