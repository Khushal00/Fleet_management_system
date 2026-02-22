"""
Service Layer - Dependency Injection Container

This module provides a centralized way to initialize all services
with proper dependency injection, including circular dependency resolution.
"""
from typing import Optional
import asyncpg
from redis import asyncio as aioredis

# Import all repositories
from app.domains.identity.repository import UserRepository
from app.domains.telemetry.repository import TelemetryRepository
from app.domains.dispatch.repository import DriverRepository, AssignmentRepository
from app.domains.fleet.repository import FleetRepository, VehicleRepository
from app.domains.monitoring.repository import AlertRepository

# Import all services
from app.domains.identity.service import IdentityService
from app.domains.telemetry.service import TelemetryService
from app.domains.dispatch.service import DispatchService
from app.domains.fleet.service import FleetService
from app.domains.monitoring.service import MonitoringService


class ServiceContainer:
    """
    Service Container - Dependency Injection Container

    Manages initialization of all services with proper dependency injection.
    Handles circular dependencies by injecting services after initialization.
    """

    def __init__(self, db: asyncpg.Pool, redis: Optional[aioredis.Redis] = None):
        """
        Initialize service container

        Args:
            db: Database connection pool
            redis: Redis client (optional)
        """
        self.db = db
        self.redis = redis

        # Initialize repositories
        self._init_repositories()

        # Initialize services (without cross-domain dependencies)
        self._init_services()

        # Inject cross-domain dependencies
        self._inject_dependencies()

    def _init_repositories(self):
        """Initialize all repositories"""
        self.user_repo = UserRepository(self.db, self.redis)
        self.telemetry_repo = TelemetryRepository(self.db, self.redis)
        self.driver_repo = DriverRepository(self.db, self.redis)
        self.assignment_repo = AssignmentRepository(self.db, self.redis)
        self.fleet_repo = FleetRepository(self.db, self.redis)
        self.vehicle_repo = VehicleRepository(self.db, self.redis)
        self.alert_repo = AlertRepository(self.db, self.redis)

    def _init_services(self):
        """Initialize all services (without cross-domain dependencies)"""
        # 1. IdentityService (no dependencies)
        self.identity_service = IdentityService(
            user_repo=self.user_repo,
            redis=self.redis
        )

        # 2. TelemetryService (no dependencies)
        self.telemetry_service = TelemetryService(
            telemetry_repo=self.telemetry_repo,
            redis=self.redis
        )

        # 3. DispatchService (needs FleetService - inject later)
        self.dispatch_service = DispatchService(
            driver_repo=self.driver_repo,
            assignment_repo=self.assignment_repo,
            fleet_service=None  # Injected later
        )

        # 4. FleetService (needs TelemetryService + DispatchService - inject later)
        self.fleet_service = FleetService(
            fleet_repo=self.fleet_repo,
            vehicle_repo=self.vehicle_repo,
            telemetry_service=None,  # Injected later
            dispatch_service=None    # Injected later
        )

        # 5. MonitoringService (needs FleetService + DispatchService - inject later)
        self.monitoring_service = MonitoringService(
            alert_repo=self.alert_repo,
            fleet_service=None,      # Injected later
            dispatch_service=None,   # Injected later
            redis=self.redis
        )

    def _inject_dependencies(self):
        """
        Inject cross-domain dependencies after all services are initialized

        This resolves circular dependencies:
        - DispatchService needs FleetService
        - FleetService needs TelemetryService + DispatchService
        - MonitoringService needs FleetService + DispatchService
        """
        # Inject FleetService into DispatchService
        self.dispatch_service.fleet_service = self.fleet_service

        # Inject TelemetryService and DispatchService into FleetService
        self.fleet_service.telemetry_service = self.telemetry_service
        self.fleet_service.dispatch_service = self.dispatch_service

        # Inject FleetService and DispatchService into MonitoringService
        self.monitoring_service.fleet_service = self.fleet_service
        self.monitoring_service.dispatch_service = self.dispatch_service

    def get_service(self, service_name: str):
        """
        Get a service by name

        Args:
            service_name: Name of the service

        Returns:
            Service instance
        """
        services = {
            'identity': self.identity_service,
            'telemetry': self.telemetry_service,
            'dispatch': self.dispatch_service,
            'fleet': self.fleet_service,
            'monitoring': self.monitoring_service
        }
        return services.get(service_name)


# Export all services and container
__all__ = [
    'ServiceContainer',
    'IdentityService',
    'TelemetryService',
    'DispatchService',
    'FleetService',
    'MonitoringService'
]
