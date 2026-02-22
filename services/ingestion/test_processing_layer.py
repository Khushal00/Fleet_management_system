"""
Test script for Processing Layer

This script tests the complete processing layer:
1. Database schema initialization
2. Service layer (TelemetryService, AlertService, etc.)
3. Processor orchestration
4. Worker function

Run this AFTER:
- Docker containers are running (docker-compose up -d)
- Database schema is initialized (python scripts/init_db.py)
"""
import asyncio
import sys
from datetime import datetime
from pathlib import Path

# Add app to path
sys.path.insert(0, str(Path(__file__).parent))

from app.db.timescale import db
from app.db.redis import cache
from app.services.processor import TelemetryProcessor


async def test_processing_layer():
    """Test the complete processing layer"""
    
    print("\n" + "="*60)
    print("🧪 Testing Processing Layer")
    print("="*60)
    
    # Connect to databases
    print("\n1️⃣ Connecting to databases...")
    await db.connect()
    await cache.connect()
    print("  ✓ Connected to TimescaleDB and Redis")
    
    # Create test payload
    print("\n2️⃣ Creating test telemetry payload...")
    test_payload = {
        "timestamp": datetime.utcnow(),
        "vehicle_id": "TEST_VEHICLE_001",
        "fleet_id": "TEST_FLEET",
        "location": {
            "latitude": 28.6139,
            "longitude": 77.2090
        },
        "vehicle_state": {
            "speed_kmh": 120.0,  # Will trigger speeding alert
            "fuel_pct": 8.0,     # Will trigger low fuel alert
            "engine_temp_celsius": 105.0,  # Will trigger overheat alert
            "battery_voltage": 12.5,
            "odometer_km": 15000.0,
            "is_moving": True,
            "engine_on": True
        }
    }
    print(f"  ✓ Test payload created for vehicle: {test_payload['vehicle_id']}")
    print(f"    - Speed: {test_payload['vehicle_state']['speed_kmh']} km/h (should trigger alert)")
    print(f"    - Fuel: {test_payload['vehicle_state']['fuel_pct']}% (should trigger alert)")
    print(f"    - Engine temp: {test_payload['vehicle_state']['engine_temp_celsius']}°C (should trigger alert)")
    
    # Test processor
    print("\n3️⃣ Testing TelemetryProcessor...")
    processor = TelemetryProcessor()
    
    try:
        result = await processor.process(test_payload)
        
        print(f"\n  📊 Processing Result:")
        print(f"    - Status: {result.status}")
        print(f"    - Telemetry written: {result.telemetry_written}")
        print(f"    - State updated: {result.state_updated}")
        print(f"    - Alerts created: {result.alerts_created}")
        print(f"    - Alerts deduplicated: {result.alerts_deduplicated}")
        print(f"    - Pub/Sub published: {result.pubsub_published}")
        print(f"    - Processing time: {result.processing_time_ms:.2f}ms")
        
        if result.errors:
            print(f"    - Errors: {result.errors}")
        
        # Verify database write
        print("\n4️⃣ Verifying database write...")
        row = await db.fetchrow(
            "SELECT * FROM vehicle_telemetry WHERE vehicle_id = $1 ORDER BY timestamp DESC LIMIT 1",
            test_payload['vehicle_id']
        )
        
        if row:
            print(f"  ✓ Telemetry found in database:")
            print(f"    - Vehicle ID: {row['vehicle_id']}")
            print(f"    - Speed: {row['speed_kmh']} km/h")
            print(f"    - Fuel: {row['fuel_pct']}%")
            print(f"    - Engine temp: {row['engine_temp_celsius']}°C")
        else:
            print(f"  ❌ Telemetry NOT found in database!")
        
        # Verify Redis state
        print("\n5️⃣ Verifying Redis live state...")
        state = await cache.get_vehicle_state(test_payload['vehicle_id'])
        
        if state:
            print(f"  ✓ Live state found in Redis:")
            print(f"    - Speed: {state.get('speed_kmh')} km/h")
            print(f"    - Fuel: {state.get('fuel_pct')}%")
            print(f"    - Engine temp: {state.get('engine_temp_celsius')}°C")
        else:
            print(f"  ❌ Live state NOT found in Redis!")
        
        # Verify alerts
        print("\n6️⃣ Verifying alerts...")
        alerts = await db.fetch(
            "SELECT * FROM vehicle_alerts WHERE vehicle_id = $1 ORDER BY timestamp DESC LIMIT 5",
            test_payload['vehicle_id']
        )
        
        if alerts:
            print(f"  ✓ {len(alerts)} alert(s) found in database:")
            for alert in alerts:
                print(f"    - {alert['alert_type']} ({alert['severity']}): {alert['message']}")
        else:
            print(f"  ⚠️ No alerts found in database")
        
        # Summary
        print("\n" + "="*60)
        if result.status == "success" and result.telemetry_written and result.state_updated:
            print("✅ Processing Layer Test PASSED!")
        else:
            print("⚠️ Processing Layer Test completed with warnings")
        print("="*60)
        
    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        # Cleanup
        print("\n7️⃣ Cleaning up...")
        await db.disconnect()
        await cache.disconnect()
        print("  ✓ Disconnected from databases")


if __name__ == "__main__":
    asyncio.run(test_processing_layer())

