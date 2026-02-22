"""
Seed test data for serving layer

This script creates test data for development and testing:
- Test fleets
- Test vehicles
- Test users
- Test drivers

⚠️ WARNING: This is for TESTING ONLY. Delete after Phase 1 testing is complete.

Usage:
    python scripts/seed_data.py
"""
import sys
import asyncio
from pathlib import Path
from datetime import datetime
from uuid import uuid4

# Add app to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import asyncpg
from app.config import settings
from passlib.context import CryptContext

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


async def seed_data():
    """Seed test data"""
    print("="*70)
    print("🌱 SEEDING TEST DATA")
    print("="*70)
    print("\n⚠️  WARNING: This is for TESTING ONLY!")
    print("   Delete this script after Phase 1 testing is complete.\n")
    print("="*70 + "\n")
    
    conn = await asyncpg.connect(settings.database_url)
    
    try:
        # 1. Create test fleets
        print("📦 Step 1: Creating test fleets...")
        
        fleet1_id = uuid4()
        fleet2_id = uuid4()
        
        await conn.execute("""
            INSERT INTO fleets (fleet_id, fleet_name, company_name, contact_email, contact_phone)
            VALUES ($1, $2, $3, $4, $5)
            ON CONFLICT (fleet_id) DO NOTHING
        """, fleet1_id, "Delhi-Jaipur Fleet", "ABC Logistics", "contact@abclogistics.com", "+91-11-12345678")
        
        await conn.execute("""
            INSERT INTO fleets (fleet_id, fleet_name, company_name, contact_email, contact_phone)
            VALUES ($1, $2, $3, $4, $5)
            ON CONFLICT (fleet_id) DO NOTHING
        """, fleet2_id, "Mumbai-Pune Fleet", "XYZ Transport", "contact@xyztransport.com", "+91-22-87654321")
        
        print(f"   ✅ Created 2 fleets")
        print(f"      - Fleet 1: {fleet1_id}")
        print(f"      - Fleet 2: {fleet2_id}")
        
        # 2. Create test vehicles
        print("\n🚗 Step 2: Creating test vehicles...")
        
        vehicle1_id = uuid4()
        vehicle2_id = uuid4()
        vehicle3_id = uuid4()
        
        await conn.execute("""
            INSERT INTO vehicles (vehicle_id, fleet_id, registration_number, make, model, year, vehicle_type, max_capacity_kg, has_refrigeration, status)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
            ON CONFLICT (registration_number) DO NOTHING
        """, vehicle1_id, fleet1_id, "DL01AB1234", "Tata", "LPT 1613", 2022, "truck", 1500.0, False, "active")
        
        await conn.execute("""
            INSERT INTO vehicles (vehicle_id, fleet_id, registration_number, make, model, year, vehicle_type, max_capacity_kg, has_refrigeration, status)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
            ON CONFLICT (registration_number) DO NOTHING
        """, vehicle2_id, fleet1_id, "DL02CD5678", "Ashok Leyland", "Dost+", 2023, "refrigerated_truck", 1000.0, True, "active")
        
        await conn.execute("""
            INSERT INTO vehicles (vehicle_id, fleet_id, registration_number, make, model, year, vehicle_type, max_capacity_kg, has_refrigeration, status)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
            ON CONFLICT (registration_number) DO NOTHING
        """, vehicle3_id, fleet2_id, "MH01EF9012", "Mahindra", "Bolero Pickup", 2021, "van", 800.0, False, "active")
        
        print(f"   ✅ Created 3 vehicles")
        print(f"      - Vehicle 1: {vehicle1_id} (DL01AB1234)")
        print(f"      - Vehicle 2: {vehicle2_id} (DL02CD5678)")
        print(f"      - Vehicle 3: {vehicle3_id} (MH01EF9012)")
        
        # 3. Create test users
        print("\n👤 Step 3: Creating test users...")
        
        # Hash password
        hashed_password = pwd_context.hash("TestPass123!")
        
        user1_id = uuid4()
        user2_id = uuid4()
        user3_id = uuid4()
        
        await conn.execute("""
            INSERT INTO users (user_id, email, password_hash, full_name, tenant_id, role)
            VALUES ($1, $2, $3, $4, $5, $6)
            ON CONFLICT (email) DO NOTHING
        """, user1_id, "manager@fleet1.com", hashed_password, "Fleet Manager 1", fleet1_id, "fleet_manager")
        
        await conn.execute("""
            INSERT INTO users (user_id, email, password_hash, full_name, tenant_id, role)
            VALUES ($1, $2, $3, $4, $5, $6)
            ON CONFLICT (email) DO NOTHING
        """, user2_id, "dispatcher@fleet1.com", hashed_password, "Dispatcher 1", fleet1_id, "dispatcher")
        
        await conn.execute("""
            INSERT INTO users (user_id, email, password_hash, full_name, tenant_id, role)
            VALUES ($1, $2, $3, $4, $5, $6)
            ON CONFLICT (email) DO NOTHING
        """, user3_id, "manager@fleet2.com", hashed_password, "Fleet Manager 2", fleet2_id, "fleet_manager")
        
        print(f"   ✅ Created 3 users (password: TestPass123!)")
        print(f"      - manager@fleet1.com (fleet_manager)")
        print(f"      - dispatcher@fleet1.com (dispatcher)")
        print(f"      - manager@fleet2.com (fleet_manager)")

        # 4. Create test drivers
        print("\n🚚 Step 4: Creating test drivers...")

        driver1_id = uuid4()
        driver2_id = uuid4()

        await conn.execute("""
            INSERT INTO drivers (driver_id, name, phone, email, fleet_id, current_vehicle_id, status, rating, total_deliveries)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
        """, driver1_id, "Rajesh Kumar", "+91-9876543210", "rajesh@fleet1.com", fleet1_id, vehicle1_id, "on_duty", 4.5, 245)

        await conn.execute("""
            INSERT INTO drivers (driver_id, name, phone, email, fleet_id, current_vehicle_id, status, rating, total_deliveries)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
        """, driver2_id, "Amit Sharma", "+91-9876543211", "amit@fleet1.com", fleet1_id, vehicle2_id, "on_duty", 4.8, 312)

        print(f"   ✅ Created 2 drivers")
        print(f"      - Rajesh Kumar (assigned to {vehicle1_id})")
        print(f"      - Amit Sharma (assigned to {vehicle2_id})")

        print("\n" + "="*70)
        print("✅ TEST DATA SEEDED SUCCESSFULLY!")
        print("="*70)

        print("\n📊 Summary:")
        print(f"   ✓ 2 fleets created")
        print(f"   ✓ 3 vehicles created")
        print(f"   ✓ 3 users created")
        print(f"   ✓ 2 drivers created")

        print("\n🔑 Test Credentials:")
        print("   Email: manager@fleet1.com")
        print("   Password: TestPass123!")

        print("\n⚠️  IMPORTANT:")
        print("   This is TEST DATA ONLY!")
        print("   Delete this script after Phase 1 testing is complete:")
        print("   rm scripts/seed_data.py")

        print("\n🚀 Next steps:")
        print("   1. Run tests: pytest tests/test_core/ -v")
        print("   2. Start API server: uvicorn app.main:app --port 8002")
        print("   3. Test login with credentials above")
        print("\n" + "="*70)

    except Exception as e:
        print("\n" + "="*70)
        print(f"❌ SEEDING FAILED!")
        print("="*70)
        print(f"\nError: {e}")
        print("\nPlease check:")
        print("  - Database is initialized (python scripts/init_db.py)")
        print("  - All tables exist")
        print("  - passlib is installed (pip install passlib[bcrypt])")
        sys.exit(1)
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(seed_data())

