#!/usr/bin/env python3
"""
Cleanup test data from database
"""
import asyncio
import asyncpg
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.config import settings


async def cleanup():
    """Delete all test data"""
    conn = await asyncpg.connect(settings.database_url)
    try:
        print("🧹 Cleaning up test data...")
        
        # Delete in reverse order of dependencies
        await conn.execute("""
            DELETE FROM vehicle_assignments 
            WHERE vehicle_id IN (
                SELECT vehicle_id FROM vehicles 
                WHERE fleet_id IN (
                    SELECT fleet_id FROM fleets 
                    WHERE fleet_name LIKE '%Test%'
                )
            )
        """)
        print("   ✅ Deleted test assignments")
        
        await conn.execute("""
            DELETE FROM drivers 
            WHERE fleet_id IN (
                SELECT fleet_id FROM fleets 
                WHERE fleet_name LIKE '%Test%'
            )
        """)
        print("   ✅ Deleted test drivers")
        
        await conn.execute("""
            DELETE FROM vehicles 
            WHERE fleet_id IN (
                SELECT fleet_id FROM fleets 
                WHERE fleet_name LIKE '%Test%'
            )
        """)
        print("   ✅ Deleted test vehicles")
        
        await conn.execute("""
            DELETE FROM users 
            WHERE tenant_id IN (
                SELECT fleet_id FROM fleets 
                WHERE fleet_name LIKE '%Test%'
            )
        """)
        print("   ✅ Deleted test users")
        
        await conn.execute("DELETE FROM fleets WHERE fleet_name LIKE '%Test%'")
        print("   ✅ Deleted test fleets")
        
        print("\n✅ Test data cleaned up successfully!")
        
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(cleanup())

