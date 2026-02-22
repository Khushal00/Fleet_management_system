"""
Database schema creation and migration
"""
import asyncpg
from app.config import settings


# SQL for creating tables
CREATE_TELEMETRY_TABLE = """
CREATE TABLE IF NOT EXISTS vehicle_telemetry (
    id BIGSERIAL,
    timestamp TIMESTAMPTZ NOT NULL,
    vehicle_id UUID NOT NULL,
    fleet_id UUID NOT NULL,

    -- Location
    latitude DOUBLE PRECISION,
    longitude DOUBLE PRECISION,

    -- Vehicle state
    speed_kmh DOUBLE PRECISION,
    fuel_pct DOUBLE PRECISION,
    engine_temp_celsius DOUBLE PRECISION,
    battery_voltage DOUBLE PRECISION,
    odometer_km DOUBLE PRECISION,

    -- Status flags
    is_moving BOOLEAN,
    engine_on BOOLEAN,

    -- Metadata
    api_key VARCHAR(100),
    raw_payload JSONB,

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW(),

    PRIMARY KEY (timestamp, vehicle_id)
);
"""

CREATE_HYPERTABLE = """
SELECT create_hypertable(
    'vehicle_telemetry', 
    'timestamp',
    if_not_exists => TRUE,
    migrate_data => TRUE
);
"""

CREATE_ALERTS_TABLE = """
CREATE TABLE IF NOT EXISTS vehicle_alerts (
    id BIGSERIAL PRIMARY KEY,
    timestamp TIMESTAMPTZ NOT NULL,
    vehicle_id UUID NOT NULL,
    fleet_id UUID NOT NULL,
    alert_type VARCHAR(50) NOT NULL,
    severity VARCHAR(20) NOT NULL,
    message TEXT,
    metadata JSONB,
    resolved BOOLEAN DEFAULT FALSE,
    resolved_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
"""

CREATE_TELEMETRY_INDEXES = """
CREATE INDEX IF NOT EXISTS idx_telemetry_vehicle 
ON vehicle_telemetry(vehicle_id, timestamp DESC);

CREATE INDEX IF NOT EXISTS idx_telemetry_fleet 
ON vehicle_telemetry(fleet_id, timestamp DESC);

CREATE INDEX IF NOT EXISTS idx_telemetry_created 
ON vehicle_telemetry(created_at DESC);
"""

CREATE_ALERTS_INDEXES = """
CREATE INDEX IF NOT EXISTS idx_alerts_vehicle 
ON vehicle_alerts(vehicle_id, timestamp DESC);

CREATE INDEX IF NOT EXISTS idx_alerts_fleet 
ON vehicle_alerts(fleet_id, timestamp DESC);

CREATE INDEX IF NOT EXISTS idx_alerts_unresolved 
ON vehicle_alerts(resolved, timestamp DESC) WHERE resolved = FALSE;
"""

# Retention policy (auto-delete data older than 90 days)
CREATE_RETENTION_POLICY = """
SELECT add_retention_policy(
    'vehicle_telemetry', 
    INTERVAL '90 days',
    if_not_exists => TRUE
);
"""


async def init_database():
    """Initialize database schema"""
    print("🔧 Initializing database schema...")
    
    conn = await asyncpg.connect(settings.database_url)
    
    try:
        # Enable TimescaleDB extension
        print("  ✓ Enabling TimescaleDB extension...")
        await conn.execute("CREATE EXTENSION IF NOT EXISTS timescaledb;")
        
        # Create telemetry table
        print("  ✓ Creating vehicle_telemetry table...")
        await conn.execute(CREATE_TELEMETRY_TABLE)
        
        # Convert to hypertable
        print("  ✓ Converting to TimescaleDB hypertable...")
        await conn.execute(CREATE_HYPERTABLE)
        
        # Create alerts table
        print("  ✓ Creating vehicle_alerts table...")
        await conn.execute(CREATE_ALERTS_TABLE)
        
        # Create indexes
        print("  ✓ Creating indexes...")
        await conn.execute(CREATE_TELEMETRY_INDEXES)
        await conn.execute(CREATE_ALERTS_INDEXES)
        
        # Add retention policy
        print("  ✓ Adding retention policy (90 days)...")
        try:
            await conn.execute(CREATE_RETENTION_POLICY)
        except Exception as e:
            print(f"  ⚠ Retention policy warning: {e}")
        
        print("✅ Database schema initialized successfully!")
        
    except Exception as e:
        print(f"❌ Error initializing database: {e}")
        raise
    finally:
        await conn.close()


if __name__ == "__main__":
    import asyncio
    asyncio.run(init_database())

