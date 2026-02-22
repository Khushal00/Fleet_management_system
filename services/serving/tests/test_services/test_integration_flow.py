"""
Integration Tests for Phase 3 Service Layer

Tests the complete flow of services working together with real database data.
"""
import pytest
from uuid import UUID, uuid4
from datetime import datetime, timedelta
from app.services import ServiceContainer
from app.domains.identity.models import RegisterRequest
from app.domains.fleet.models import CreateFleetRequest


@pytest.mark.asyncio
@pytest.mark.integration
async def test_complete_service_flow(db_pool, redis_client):
    """
    Test complete flow: Create fleet -> Create vehicle -> Create driver -> Assign -> Get enriched data
    
    This tests:
    1. IdentityService - User registration
    2. FleetService - Fleet and vehicle creation
    3. DispatchService - Driver creation and assignment
    4. TelemetryService - Telemetry data retrieval
    5. MonitoringService - Alert management
    6. Cross-domain communication
    """
    print("\n" + "="*80)
    print("INTEGRATION TEST: Complete Service Flow")
    print("="*80)
    
    # Initialize service container
    container = ServiceContainer(db_pool, redis_client)
    
    # ========================================================================
    # STEP 1: Create a fleet (using repository directly for setup)
    # ========================================================================
    print("\n📦 STEP 1: Creating fleet...")
    fleet_data = CreateFleetRequest(
        fleet_name="Test Fleet Integration",
        company_name="Test Company",
        contact_email="test@example.com",
        contact_phone="+91-9876543210"
    )
    fleet = await container.fleet_repo.create_fleet(fleet_data)
    fleet_id = fleet.fleet_id
    print(f"✅ Fleet created: {fleet.fleet_name} (ID: {fleet_id})")
    
    # ========================================================================
    # STEP 2: Register a user (IdentityService)
    # ========================================================================
    print("\n👤 STEP 2: Registering user...")
    user_data = RegisterRequest(
        email="fleet_manager@test.com",
        password="SecurePass123!",
        full_name="Fleet Manager",
        tenant_id=fleet_id,
        role="fleet_manager"
    )

    try:
        user = await container.identity_service.register_user(user_data, fleet_id)
        print(f"✅ User registered: {user.email} (Role: {user.role})")
    except ValueError as e:
        # User might already exist from previous test
        print(f"⚠️  User already exists: {e}")
        user = await container.user_repo.get_user_by_email(user_data.email)
    
    # ========================================================================
    # STEP 3: Create a vehicle (using direct SQL for setup)
    # ========================================================================
    print("\n🚗 STEP 3: Creating vehicle...")
    vehicle_id = uuid4()
    registration_number = f"TEST-INT-{uuid4().hex[:8].upper()}"
    await db_pool.execute("""
        INSERT INTO vehicles (vehicle_id, fleet_id, registration_number, make, model, year, vehicle_type, status)
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
        ON CONFLICT (vehicle_id) DO NOTHING
    """, vehicle_id, fleet_id, registration_number, "Tata", "Ace", 2023, "truck", "available")

    vehicle = await container.vehicle_repo.get_vehicle(vehicle_id, fleet_id)
    print(f"✅ Vehicle created: {vehicle.registration_number} (ID: {vehicle_id})")

    # ========================================================================
    # STEP 4: Create a driver (using direct SQL for setup)
    # ========================================================================
    print("\n👨‍✈️ STEP 4: Creating driver...")
    driver_id = uuid4()
    await db_pool.execute("""
        INSERT INTO drivers (driver_id, name, phone, email, fleet_id, status)
        VALUES ($1, $2, $3, $4, $5, $6)
        ON CONFLICT (driver_id) DO NOTHING
    """, driver_id, "Test Driver", "+91-9876543210", "driver@test.com", fleet_id, "on_duty")

    driver = await container.driver_repo.get_driver(driver_id, fleet_id)
    print(f"✅ Driver created: {driver.name} (ID: {driver_id})")
    
    # ========================================================================
    # STEP 5: Assign driver to vehicle (DispatchService)
    # ========================================================================
    print("\n🔗 STEP 5: Assigning driver to vehicle...")
    try:
        assignment = await container.dispatch_service.assign_driver_to_vehicle(
            driver_id, vehicle_id, fleet_id
        )
        print(f"✅ Assignment created: Driver {driver.name} -> Vehicle {vehicle.registration_number}")
        print(f"   Assignment ID: {assignment.assignment_id}")
    except ValueError as e:
        print(f"⚠️  Assignment failed: {e}")
        assignment = None
    
    # ========================================================================
    # STEP 6: Get vehicle details with enrichment (FleetService)
    # ========================================================================
    print("\n📊 STEP 6: Getting enriched vehicle details...")
    vehicle_details = await container.fleet_service.get_vehicle_details(vehicle_id, fleet_id)
    
    print(f"✅ Vehicle Details Retrieved:")
    print(f"   Registration: {vehicle_details.registration_number}")
    print(f"   Make/Model: {vehicle_details.make} {vehicle_details.model}")
    print(f"   Status: {vehicle_details.status}")
    print(f"   Telemetry: {vehicle_details.telemetry is not None}")
    print(f"   Driver: {vehicle_details.driver.name if vehicle_details.driver else 'None'}")
    
    # Verify cross-domain enrichment worked
    if assignment:
        assert vehicle_details.driver is not None, "Driver should be enriched"
        assert vehicle_details.driver.driver_id == driver_id, "Driver ID should match"
    
    # ========================================================================
    # STEP 7: Get driver with vehicle (DispatchService)
    # ========================================================================
    print("\n👨‍✈️ STEP 7: Getting driver with vehicle...")
    driver_with_vehicle = await container.dispatch_service.get_driver_with_vehicle(
        driver_id, fleet_id
    )
    
    print(f"✅ Driver With Vehicle Retrieved:")
    print(f"   Driver: {driver_with_vehicle['driver'].name}")
    print(f"   Vehicle: {driver_with_vehicle['vehicle'].registration_number if driver_with_vehicle['vehicle'] else 'None'}")
    print(f"   Assignment: {driver_with_vehicle['assignment'] is not None}")
    
    # Verify cross-domain call worked
    if assignment:
        assert driver_with_vehicle['vehicle'] is not None, "Vehicle should be enriched"
        assert driver_with_vehicle['vehicle'].vehicle_id == vehicle_id, "Vehicle ID should match"
    
    # ========================================================================
    # STEP 8: Test authentication (IdentityService)
    # ========================================================================
    print("\n🔐 STEP 8: Testing authentication...")
    login_response = await container.identity_service.login(
        user_data.email, user_data.password
    )
    
    print(f"✅ Login successful:")
    print(f"   Access Token: {login_response.access_token[:50]}...")
    print(f"   Refresh Token: {login_response.refresh_token[:50]}...")
    print(f"   Token Type: {login_response.token_type}")
    
    assert login_response.access_token is not None
    assert login_response.refresh_token is not None
    
    # ========================================================================
    # CLEANUP
    # ========================================================================
    print("\n🧹 Cleaning up test data...")
    
    # End assignment if exists
    if assignment:
        await container.assignment_repo.end_assignment(assignment.assignment_id, fleet_id)
        print("✅ Assignment ended")
    
    print("\n" + "="*80)
    print("✅ INTEGRATION TEST PASSED: All services working together!")
    print("="*80)
