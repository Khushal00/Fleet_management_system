"""
Database Initialization Script

This script creates the database schema for the ingestion service.

Creates:
- vehicle_telemetry hypertable (TimescaleDB)
- vehicle_alerts table
- Indexes for efficient queries
- Retention policy (90 days)

Usage:
    python scripts/init_db.py
    
Run this script:
- Once when setting up the project
- After dropping/recreating the database
- When deploying to a new environment

Note: This script is idempotent - safe to run multiple times
"""
import sys
import asyncio
from pathlib import Path

# Add app to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.db.schema import init_database


async def main():
    """Main entry point"""
    print("="*60)
    print("🔧 Database Initialization")
    print("="*60)
    print("\nThis will create:")
    print("  - vehicle_telemetry hypertable")
    print("  - vehicle_alerts table")
    print("  - Indexes")
    print("  - Retention policy (90 days)")
    print("\n" + "="*60 + "\n")
    
    try:
        await init_database()
        print("\n" + "="*60)
        print("✅ Database initialization complete!")
        print("="*60)
        print("\nNext steps:")
        print("  1. Start the API server:")
        print("     uvicorn app.main:app --host 0.0.0.0 --port 8001")
        print("\n  2. Start the workers:")
        print("     python scripts/run_worker.py")
        print("\n" + "="*60)
        
    except Exception as e:
        print("\n" + "="*60)
        print(f"❌ Database initialization failed!")
        print("="*60)
        print(f"\nError: {e}")
        print("\nPlease check:")
        print("  - TimescaleDB is running (docker-compose up -d)")
        print("  - Database credentials in .env are correct")
        print("  - TimescaleDB extension is available")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())

