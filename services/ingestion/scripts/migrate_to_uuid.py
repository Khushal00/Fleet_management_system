#!/usr/bin/env python3
"""
Migration script to change vehicle_id and fleet_id from VARCHAR to UUID

WARNING: This will DROP existing data in vehicle_telemetry and vehicle_alerts tables!

This migration:
1. Drops vehicle_telemetry hypertable
2. Drops vehicle_alerts table
3. Recreates both tables with UUID columns
4. Recreates indexes

Usage:
    python scripts/migrate_to_uuid.py
"""
import asyncio
import asyncpg
import sys
from pathlib import Path

# Add app to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.config import settings


async def migrate():
    """Run migration"""
    print("="*70)
    print("⚠️  MIGRATION: VARCHAR to UUID")
    print("="*70)
    print("\n⚠️  WARNING: This will DELETE all existing data!")
    print("\nThis migration will:")
    print("  1. Drop vehicle_telemetry hypertable")
    print("  2. Drop vehicle_alerts table")
    print("  3. Recreate tables with UUID columns")
    print("  4. Recreate indexes")
    print("\n" + "="*70)
    
    response = input("\n❓ Are you sure you want to continue? (yes/no): ")
    if response.lower() != 'yes':
        print("\n❌ Migration cancelled")
        return
    
    conn = await asyncpg.connect(settings.database_url)
    
    try:
        print("\n🔧 Starting migration...")
        
        # Drop tables
        print("\n  1️⃣  Dropping vehicle_telemetry table...")
        await conn.execute("DROP TABLE IF EXISTS vehicle_telemetry CASCADE;")
        print("     ✅ Dropped")
        
        print("\n  2️⃣  Dropping vehicle_alerts table...")
        await conn.execute("DROP TABLE IF EXISTS vehicle_alerts CASCADE;")
        print("     ✅ Dropped")
        
        # Now run the init_db script to recreate everything
        print("\n  3️⃣  Recreating tables with UUID columns...")
        from app.db.schema import init_database
        await init_database()
        
        print("\n" + "="*70)
        print("✅ Migration completed successfully!")
        print("="*70)
        print("\n📝 Changes:")
        print("  - vehicle_telemetry.vehicle_id: VARCHAR(50) → UUID")
        print("  - vehicle_telemetry.fleet_id: VARCHAR(50) → UUID")
        print("  - vehicle_alerts.vehicle_id: VARCHAR(50) → UUID")
        print("  - vehicle_alerts.fleet_id: VARCHAR(50) → UUID")
        print("\n" + "="*70)
        
    except Exception as e:
        print("\n" + "="*70)
        print(f"❌ Migration failed!")
        print("="*70)
        print(f"\nError: {e}")
        sys.exit(1)
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(migrate())

