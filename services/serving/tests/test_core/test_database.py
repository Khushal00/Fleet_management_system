"""
Tests for database connection and PostGIS functionality
"""
import pytest


@pytest.mark.asyncio
async def test_database_connection(db_conn):
    """Test basic database connection"""
    result = await db_conn.fetchval('SELECT 1')
    assert result == 1


@pytest.mark.asyncio
async def test_postgis_enabled(db_conn):
    """Test that PostGIS extension is enabled"""
    result = await db_conn.fetchval('SELECT PostGIS_Version()')
    assert result is not None
    print(f"\n✅ PostGIS version: {result}")


@pytest.mark.asyncio
async def test_timescaledb_enabled(db_conn):
    """Test that TimescaleDB extension is enabled"""
    result = await db_conn.fetchval(
        "SELECT extversion FROM pg_extension WHERE extname = 'timescaledb'"
    )
    assert result is not None
    print(f"\n✅ TimescaleDB version: {result}")


@pytest.mark.asyncio
async def test_tables_exist(db_conn):
    """Test that all required tables exist"""
    # Check new tables
    tables = await db_conn.fetch("""
        SELECT table_name
        FROM information_schema.tables
        WHERE table_schema = 'public'
        AND table_name IN ('fleets', 'vehicles', 'users', 'drivers', 'vehicle_assignments', 'refresh_tokens')
        ORDER BY table_name
    """)

    table_names = [row['table_name'] for row in tables]
    print(f"\n✅ Found tables: {table_names}")

    assert 'fleets' in table_names
    assert 'vehicles' in table_names
    assert 'users' in table_names
    assert 'drivers' in table_names
    assert 'vehicle_assignments' in table_names
    assert 'refresh_tokens' in table_names


@pytest.mark.asyncio
async def test_spatial_index_exists(db_conn):
    """Test that spatial index on vehicle_telemetry exists"""
    result = await db_conn.fetchval("""
        SELECT indexname
        FROM pg_indexes
        WHERE tablename = 'vehicle_telemetry'
        AND indexname = 'idx_telemetry_location_point'
    """)

    assert result == 'idx_telemetry_location_point'
    print(f"\n✅ Spatial index exists: {result}")


@pytest.mark.asyncio
async def test_geography_column_exists(db_conn):
    """Test that location_point geography column exists"""
    result = await db_conn.fetchval("""
        SELECT column_name
        FROM information_schema.columns
        WHERE table_name = 'vehicle_telemetry'
        AND column_name = 'location_point'
    """)

    assert result == 'location_point'
    print(f"\n✅ Geography column exists: {result}")


@pytest.mark.asyncio
async def test_postgis_query(db_conn):
    """Test a basic PostGIS query"""
    # Create a point and calculate distance
    result = await db_conn.fetchval("""
        SELECT ST_Distance(
            ST_MakePoint(77.1025, 28.7041)::geography,
            ST_MakePoint(77.2167, 28.6315)::geography
        ) / 1000 AS distance_km
    """)

    assert result is not None
    assert result > 0
    print(f"\n✅ PostGIS distance calculation works: {result:.2f} km")

