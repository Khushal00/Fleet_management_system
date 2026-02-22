"""
Test Service Container and Dependency Injection
"""
import pytest
from app.services import ServiceContainer


@pytest.mark.asyncio
async def test_service_container_initialization(db_pool, redis_client):
    """Test that service container initializes all services correctly"""
    # Create service container
    container = ServiceContainer(db_pool, redis_client)
    
    # Verify all repositories are initialized
    assert container.user_repo is not None
    assert container.telemetry_repo is not None
    assert container.driver_repo is not None
    assert container.assignment_repo is not None
    assert container.fleet_repo is not None
    assert container.vehicle_repo is not None
    assert container.alert_repo is not None
    
    # Verify all services are initialized
    assert container.identity_service is not None
    assert container.telemetry_service is not None
    assert container.dispatch_service is not None
    assert container.fleet_service is not None
    assert container.monitoring_service is not None
    
    print("\n✅ All services initialized successfully")


@pytest.mark.asyncio
async def test_circular_dependency_resolution(db_pool, redis_client):
    """Test that circular dependencies are resolved correctly"""
    container = ServiceContainer(db_pool, redis_client)
    
    # Verify DispatchService has FleetService injected
    assert container.dispatch_service.fleet_service is not None
    assert container.dispatch_service.fleet_service == container.fleet_service
    
    # Verify FleetService has TelemetryService and DispatchService injected
    assert container.fleet_service.telemetry_service is not None
    assert container.fleet_service.dispatch_service is not None
    assert container.fleet_service.telemetry_service == container.telemetry_service
    assert container.fleet_service.dispatch_service == container.dispatch_service
    
    # Verify MonitoringService has FleetService and DispatchService injected
    assert container.monitoring_service.fleet_service is not None
    assert container.monitoring_service.dispatch_service is not None
    assert container.monitoring_service.fleet_service == container.fleet_service
    assert container.monitoring_service.dispatch_service == container.dispatch_service
    
    print("\n✅ Circular dependencies resolved correctly")


@pytest.mark.asyncio
async def test_get_service_by_name(db_pool, redis_client):
    """Test getting services by name"""
    container = ServiceContainer(db_pool, redis_client)
    
    # Get services by name
    identity = container.get_service('identity')
    telemetry = container.get_service('telemetry')
    dispatch = container.get_service('dispatch')
    fleet = container.get_service('fleet')
    monitoring = container.get_service('monitoring')
    
    # Verify correct services are returned
    assert identity == container.identity_service
    assert telemetry == container.telemetry_service
    assert dispatch == container.dispatch_service
    assert fleet == container.fleet_service
    assert monitoring == container.monitoring_service
    
    # Test invalid service name
    invalid = container.get_service('invalid')
    assert invalid is None
    
    print("\n✅ Service retrieval by name works correctly")


@pytest.mark.asyncio
async def test_service_repository_connections(db_pool, redis_client):
    """Test that services have correct repository connections"""
    container = ServiceContainer(db_pool, redis_client)
    
    # Verify IdentityService has correct repositories
    assert container.identity_service.user_repo == container.user_repo
    assert container.identity_service.redis == redis_client
    
    # Verify TelemetryService has correct repositories
    assert container.telemetry_service.telemetry_repo == container.telemetry_repo
    assert container.telemetry_service.redis == redis_client
    
    # Verify DispatchService has correct repositories
    assert container.dispatch_service.driver_repo == container.driver_repo
    assert container.dispatch_service.assignment_repo == container.assignment_repo
    
    # Verify FleetService has correct repositories
    assert container.fleet_service.fleet_repo == container.fleet_repo
    assert container.fleet_service.vehicle_repo == container.vehicle_repo
    
    # Verify MonitoringService has correct repositories
    assert container.monitoring_service.alert_repo == container.alert_repo
    assert container.monitoring_service.redis == redis_client
    
    print("\n✅ All services have correct repository connections")


@pytest.mark.asyncio
async def test_service_cross_domain_references(db_pool, redis_client):
    """Test that cross-domain service references are correct"""
    container = ServiceContainer(db_pool, redis_client)
    
    # Test that services can access each other through injected dependencies
    # DispatchService -> FleetService
    assert container.dispatch_service.fleet_service is container.fleet_service
    
    # FleetService -> TelemetryService
    assert container.fleet_service.telemetry_service is container.telemetry_service
    
    # FleetService -> DispatchService
    assert container.fleet_service.dispatch_service is container.dispatch_service
    
    # MonitoringService -> FleetService
    assert container.monitoring_service.fleet_service is container.fleet_service
    
    # MonitoringService -> DispatchService
    assert container.monitoring_service.dispatch_service is container.dispatch_service
    
    # Verify no circular reference issues (should not raise errors)
    _ = container.dispatch_service.fleet_service.dispatch_service
    _ = container.fleet_service.dispatch_service.fleet_service
    
    print("\n✅ Cross-domain service references are correct")

