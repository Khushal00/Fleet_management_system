"""
Database Initialization Script for Serving Layer

This script:
1. Enables PostGIS extension
2. Adds geography column to vehicle_telemetry table
3. Creates spatial index for geospatial queries
4. Creates new tables for serving layer (users, fleets, vehicles, drivers, assignments)
5. Updates existing data with geography points

Usage:
    python scripts/init_db.py

Note: This script is idempotent - safe to run multiple times
"""
import sys
import asyncio
from pathlib import Path

# Add app to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import asyncpg
from app.config import settings


# SQL Scripts
ENABLE_POSTGIS = """
CREATE EXTENSION IF NOT EXISTS postgis;
"""

ADD_GEOGRAPHY_COLUMN = """
ALTER TABLE vehicle_telemetry
ADD COLUMN IF NOT EXISTS location_point geography(POINT, 4326);
"""

CREATE_SPATIAL_INDEX = """
CREATE INDEX IF NOT EXISTS idx_telemetry_location_point
ON vehicle_telemetry USING GIST (location_point);
"""

UPDATE_EXISTING_DATA = """
UPDATE vehicle_telemetry
SET location_point = ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography
WHERE location_point IS NULL 
  AND latitude IS NOT NULL 
  AND longitude IS NOT NULL;
"""

CREATE_FLEETS_TABLE = """
CREATE TABLE IF NOT EXISTS fleets (
    fleet_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    fleet_name VARCHAR(255) NOT NULL,
    company_name VARCHAR(255),
    contact_email VARCHAR(255),
    contact_phone VARCHAR(20),
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_fleets_active ON fleets(is_active);
"""

CREATE_VEHICLES_TABLE = """
CREATE TABLE IF NOT EXISTS vehicles (
    vehicle_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    fleet_id UUID NOT NULL,
    registration_number VARCHAR(50) UNIQUE,
    make VARCHAR(100),
    model VARCHAR(100),
    year INTEGER,
    vehicle_type VARCHAR(50),
    max_capacity_kg DECIMAL(10,2),
    has_refrigeration BOOLEAN DEFAULT false,
    status VARCHAR(50) DEFAULT 'active',
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    
    CONSTRAINT fk_fleet FOREIGN KEY (fleet_id) REFERENCES fleets(fleet_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_vehicles_fleet ON vehicles(fleet_id);
CREATE INDEX IF NOT EXISTS idx_vehicles_status ON vehicles(status);
CREATE INDEX IF NOT EXISTS idx_vehicles_registration ON vehicles(registration_number);
"""

CREATE_USERS_TABLE = """
CREATE TABLE IF NOT EXISTS users (
    user_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(255) NOT NULL,
    tenant_id UUID NOT NULL,
    role VARCHAR(50) NOT NULL,
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    
    CONSTRAINT fk_tenant FOREIGN KEY (tenant_id) REFERENCES fleets(fleet_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
CREATE INDEX IF NOT EXISTS idx_users_tenant ON users(tenant_id);
CREATE INDEX IF NOT EXISTS idx_users_role ON users(role);
"""

CREATE_REFRESH_TOKENS_TABLE = """
CREATE TABLE IF NOT EXISTS refresh_tokens (
    token_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    token_hash VARCHAR(255) NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    
    CONSTRAINT fk_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_refresh_tokens_user ON refresh_tokens(user_id);
CREATE INDEX IF NOT EXISTS idx_refresh_tokens_hash ON refresh_tokens(token_hash);
CREATE INDEX IF NOT EXISTS idx_refresh_tokens_expires ON refresh_tokens(expires_at);
"""

CREATE_DRIVERS_TABLE = """
CREATE TABLE IF NOT EXISTS drivers (
    driver_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    phone VARCHAR(20),
    email VARCHAR(255),
    fleet_id UUID NOT NULL,
    current_vehicle_id UUID,
    status VARCHAR(50) DEFAULT 'off_duty',
    rating DECIMAL(3,2) DEFAULT 5.0,
    total_deliveries INTEGER DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    
    CONSTRAINT fk_fleet FOREIGN KEY (fleet_id) REFERENCES fleets(fleet_id) ON DELETE CASCADE,
    CONSTRAINT fk_vehicle FOREIGN KEY (current_vehicle_id) REFERENCES vehicles(vehicle_id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_drivers_fleet ON drivers(fleet_id);
CREATE INDEX IF NOT EXISTS idx_drivers_vehicle ON drivers(current_vehicle_id);
CREATE INDEX IF NOT EXISTS idx_drivers_status ON drivers(status);
"""

CREATE_ASSIGNMENTS_TABLE = """
CREATE TABLE IF NOT EXISTS vehicle_assignments (
    assignment_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vehicle_id UUID NOT NULL,
    driver_id UUID NOT NULL,
    status VARCHAR(50) DEFAULT 'pending',
    pickup_location JSONB,
    delivery_location JSONB,
    item_type VARCHAR(100),
    item_weight_kg DECIMAL(10,2),
    assigned_at TIMESTAMPTZ DEFAULT NOW(),
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,

    CONSTRAINT fk_vehicle FOREIGN KEY (vehicle_id) REFERENCES vehicles(vehicle_id) ON DELETE CASCADE,
    CONSTRAINT fk_driver FOREIGN KEY (driver_id) REFERENCES drivers(driver_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_assignments_vehicle ON vehicle_assignments(vehicle_id);
CREATE INDEX IF NOT EXISTS idx_assignments_driver ON vehicle_assignments(driver_id);
CREATE INDEX IF NOT EXISTS idx_assignments_status ON vehicle_assignments(status);
CREATE INDEX IF NOT EXISTS idx_assignments_assigned_at ON vehicle_assignments(assigned_at DESC);
"""


async def init_database():
    """Initialize database schema for serving layer"""
    print("="*70)
    print("🔧 DATABASE INITIALIZATION - SERVING LAYER")
    print("="*70)
    print("\nThis will:")
    print("  1. Enable PostGIS extension")
    print("  2. Add geography column to vehicle_telemetry")
    print("  3. Create spatial index (GIST)")
    print("  4. Create new tables (fleets, vehicles, users, drivers, assignments)")
    print("  5. Update existing telemetry data with geography points")
    print("\n" + "="*70 + "\n")

    conn = await asyncpg.connect(settings.database_url)

    try:
        # 1. Enable PostGIS extension
        print("📍 Step 1: Enabling PostGIS extension...")
        await conn.execute(ENABLE_POSTGIS)
        postgis_version = await conn.fetchval('SELECT PostGIS_Version()')
        print(f"   ✅ PostGIS enabled (version: {postgis_version})")

        # 2. Add geography column to vehicle_telemetry
        print("\n📍 Step 2: Adding geography column to vehicle_telemetry...")
        await conn.execute(ADD_GEOGRAPHY_COLUMN)
        print("   ✅ Geography column added")

        # 3. Create spatial index
        print("\n📍 Step 3: Creating spatial index (GIST)...")
        await conn.execute(CREATE_SPATIAL_INDEX)
        print("   ✅ Spatial index created (idx_telemetry_location_point)")

        # 4. Update existing data
        print("\n📍 Step 4: Updating existing telemetry data with geography points...")
        result = await conn.execute(UPDATE_EXISTING_DATA)
        rows_updated = result.split()[-1] if result else "0"
        print(f"   ✅ Updated {rows_updated} rows with geography points")

        # 5. Create fleets table
        print("\n📍 Step 5: Creating fleets table...")
        await conn.execute(CREATE_FLEETS_TABLE)
        print("   ✅ Fleets table created")

        # 6. Create vehicles table
        print("\n📍 Step 6: Creating vehicles table...")
        await conn.execute(CREATE_VEHICLES_TABLE)
        print("   ✅ Vehicles table created")

        # 7. Create users table
        print("\n📍 Step 7: Creating users table...")
        await conn.execute(CREATE_USERS_TABLE)
        print("   ✅ Users table created")

        # 8. Create refresh_tokens table
        print("\n📍 Step 8: Creating refresh_tokens table...")
        await conn.execute(CREATE_REFRESH_TOKENS_TABLE)
        print("   ✅ Refresh tokens table created")

        # 9. Create drivers table
        print("\n📍 Step 9: Creating drivers table...")
        await conn.execute(CREATE_DRIVERS_TABLE)
        print("   ✅ Drivers table created")

        # 10. Create vehicle_assignments table
        print("\n📍 Step 10: Creating vehicle_assignments table...")
        await conn.execute(CREATE_ASSIGNMENTS_TABLE)
        print("   ✅ Vehicle assignments table created")

        print("\n" + "="*70)
        print("✅ DATABASE INITIALIZATION COMPLETE!")
        print("="*70)

        # Show summary
        print("\n📊 Summary:")
        print("   ✓ PostGIS extension enabled")
        print("   ✓ Spatial index created on vehicle_telemetry")
        print("   ✓ 6 new tables created:")
        print("     - fleets")
        print("     - vehicles")
        print("     - users")
        print("     - refresh_tokens")
        print("     - drivers")
        print("     - vehicle_assignments")

        print("\n📝 Note on IDs:")
        print("   ✅ Ingestion and serving both use UUID for vehicle_id and fleet_id")
        print("   ✅ Consistent types across vehicle_telemetry, vehicle_alerts, fleets, vehicles")

        print("\n🚀 Next steps:")
        print("   1. Run seed data script: python scripts/seed_data.py")
        print("   2. Test connections: pytest tests/test_core/ -v")
        print("   3. Start API server: uvicorn app.main:app --port 8002")
        print("\n" + "="*70)

    except Exception as e:
        print("\n" + "="*70)
        print(f"❌ DATABASE INITIALIZATION FAILED!")
        print("="*70)
        print(f"\nError: {e}")
        print("\nPlease check:")
        print("  - TimescaleDB is running (docker-compose up -d)")
        print("  - Database credentials in .env are correct")
        print("  - PostGIS extension is available")
        print("  - You have necessary permissions")
        sys.exit(1)
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(init_database())

