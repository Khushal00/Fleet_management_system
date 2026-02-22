"""
Test script to verify Ingestion Service setup
"""
import asyncio
import sys
from datetime import datetime
from app.config import settings
from app.db.timescale import db


async def test_configuration():
    """Test 1: Configuration loading"""
    print("\n" + "="*60)
    print("TEST 1: Configuration Loading")
    print("="*60)
    
    try:
        print(f"✅ Service Name: {settings.service_name}")
        print(f"✅ Service Version: {settings.service_version}")
        print(f"✅ Database URL: {settings.database_url}")
        print(f"✅ Redis URL: {settings.redis_url}")
        print(f"✅ API Keys: {len(settings.api_keys_list)} keys loaded")
        print(f"   Keys: {', '.join(settings.api_keys_list[:2])}...")
        print("\n✅ TEST 1 PASSED: Configuration loaded successfully")
        return True
    except Exception as e:
        print(f"\n❌ TEST 1 FAILED: {e}")
        return False


async def test_timescale_connection():
    """Test 2: TimescaleDB connection"""
    print("\n" + "="*60)
    print("TEST 2: TimescaleDB Connection")
    print("="*60)
    
    try:
        # Connect to database
        await db.connect()
        print("✅ Connection pool created")
        
        # Test query
        version = await db.fetchval("SELECT version();")
        print(f"✅ PostgreSQL version: {version[:50]}...")
        
        # Check TimescaleDB extension
        timescale_version = await db.fetchval(
            "SELECT extversion FROM pg_extension WHERE extname = 'timescaledb';"
        )
        print(f"✅ TimescaleDB version: {timescale_version}")
        
        # Disconnect
        await db.disconnect()
        print("✅ Connection pool closed")
        
        print("\n✅ TEST 2 PASSED: TimescaleDB connection working")
        return True
    except Exception as e:
        print(f"\n❌ TEST 2 FAILED: {e}")
        return False


async def test_database_schema():
    """Test 3: Database schema verification"""
    print("\n" + "="*60)
    print("TEST 3: Database Schema Verification")
    print("="*60)
    
    try:
        await db.connect()
        
        # Check if tables exist
        tables = await db.fetch("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = 'public' 
            AND table_type = 'BASE TABLE'
            ORDER BY table_name;
        """)
        
        table_names = [row['table_name'] for row in tables]
        print(f"✅ Tables found: {', '.join(table_names)}")
        
        # Verify vehicle_telemetry table
        if 'vehicle_telemetry' in table_names:
            print("✅ vehicle_telemetry table exists")
            
            # Check if it's a hypertable
            is_hypertable = await db.fetchval("""
                SELECT COUNT(*) 
                FROM timescaledb_information.hypertables 
                WHERE hypertable_name = 'vehicle_telemetry';
            """)
            
            if is_hypertable:
                print("✅ vehicle_telemetry is a hypertable (time-series optimized)")
            else:
                print("⚠️  vehicle_telemetry is NOT a hypertable")
        else:
            print("❌ vehicle_telemetry table NOT found")
            await db.disconnect()
            return False
        
        # Verify vehicle_alerts table
        if 'vehicle_alerts' in table_names:
            print("✅ vehicle_alerts table exists")
        else:
            print("❌ vehicle_alerts table NOT found")
            await db.disconnect()
            return False
        
        # Check indexes
        indexes = await db.fetch("""
            SELECT indexname 
            FROM pg_indexes 
            WHERE schemaname = 'public' 
            AND tablename IN ('vehicle_telemetry', 'vehicle_alerts')
            ORDER BY indexname;
        """)
        
        index_names = [row['indexname'] for row in indexes]
        print(f"✅ Indexes found: {len(index_names)} indexes")
        for idx in index_names[:5]:  # Show first 5
            print(f"   - {idx}")
        
        await db.disconnect()
        print("\n✅ TEST 3 PASSED: Database schema is correct")
        return True
    except Exception as e:
        print(f"\n❌ TEST 3 FAILED: {e}")
        await db.disconnect()
        return False


async def test_database_write_read():
    """Test 4: Database write and read operations"""
    print("\n" + "="*60)
    print("TEST 4: Database Write/Read Operations")
    print("="*60)
    
    try:
        await db.connect()
        
        # Insert test data
        test_vehicle_id = "TEST_VEHICLE_001"
        test_timestamp = datetime.utcnow()
        
        await db.execute("""
            INSERT INTO vehicle_telemetry (
                timestamp, vehicle_id, fleet_id,
                latitude, longitude, speed_kmh, fuel_pct,
                engine_temp_celsius, battery_voltage, odometer_km,
                is_moving, engine_on, api_key
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)
        """, test_timestamp, test_vehicle_id, "test_fleet",
            28.7041, 77.1025, 65.5, 75.0,
            85.0, 12.5, 1234.5,
            True, True, "test_api_key"
        )
        print(f"✅ Inserted test record for {test_vehicle_id}")
        
        # Read back the data
        row = await db.fetchrow("""
            SELECT * FROM vehicle_telemetry 
            WHERE vehicle_id = $1 
            ORDER BY timestamp DESC 
            LIMIT 1
        """, test_vehicle_id)
        
        if row:
            print(f"✅ Read back test record:")
            print(f"   Vehicle ID: {row['vehicle_id']}")
            print(f"   Location: ({row['latitude']}, {row['longitude']})")
            print(f"   Speed: {row['speed_kmh']} km/h")
            print(f"   Fuel: {row['fuel_pct']}%")
        else:
            print("❌ Could not read back test record")
            await db.disconnect()
            return False
        
        # Clean up test data
        await db.execute("""
            DELETE FROM vehicle_telemetry WHERE vehicle_id = $1
        """, test_vehicle_id)
        print(f"✅ Cleaned up test record")
        
        await db.disconnect()
        print("\n✅ TEST 4 PASSED: Database write/read working")
        return True
    except Exception as e:
        print(f"\n❌ TEST 4 FAILED: {e}")
        await db.disconnect()
        return False


async def main():
    """Run all tests"""
    print("\n" + "🧪 " + "="*58)
    print("🧪  INGESTION SERVICE - SETUP VERIFICATION TESTS")
    print("🧪 " + "="*58)
    
    results = []
    
    # Run tests
    results.append(await test_configuration())
    results.append(await test_timescale_connection())
    results.append(await test_database_schema())
    results.append(await test_database_write_read())
    
    # Summary
    print("\n" + "="*60)
    print("TEST SUMMARY")
    print("="*60)
    
    passed = sum(results)
    total = len(results)
    
    print(f"Tests Passed: {passed}/{total}")
    
    if passed == total:
        print("\n🎉 ALL TESTS PASSED! Setup is working correctly!")
        print("\n✅ Ready to proceed with implementation:")
        print("   1. Redis connection module")
        print("   2. Pydantic models")
        print("   3. FastAPI app + API layer")
        print("   4. ARQ worker + Processing layer")
        return 0
    else:
        print(f"\n❌ {total - passed} TEST(S) FAILED! Fix issues before proceeding.")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)

