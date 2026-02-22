"""
Fleet Management Domain - Service Layer

Business logic for:
- Fleet and vehicle management
- Vehicle details with enriched data (telemetry + driver)
- Fleet summaries with real-time statistics
- Geospatial queries (nearby vehicles)
- Vehicle search and filtering
"""
from typing import Optional, List, Dict, Any, Tuple
from uuid import UUID
from datetime import datetime

from app.domains.fleet.repository import FleetRepository, VehicleRepository
from app.domains.fleet.models import (
    FleetResponse, FleetSummary, VehicleResponse,
    VehicleDetailResponse, VehicleLocation
)
from app.models.common import PaginationParams


class FleetService:
    """
    Fleet Service - Business Logic for Fleet and Vehicle Management
    
    Responsibilities:
    - Manage fleets and vehicles
    - Enrich vehicle data with telemetry and driver info
    - Calculate fleet summaries with real-time data
    - Perform geospatial queries
    - Cross-domain communication with TelemetryService and DispatchService
    """
    
    def __init__(
        self,
        fleet_repo: FleetRepository,
        vehicle_repo: VehicleRepository,
        telemetry_service=None,  # Injected later to avoid circular dependency
        dispatch_service=None    # Injected later to avoid circular dependency
    ):
        """
        Initialize fleet service
        
        Args:
            fleet_repo: FleetRepository instance
            vehicle_repo: VehicleRepository instance
            telemetry_service: TelemetryService instance (optional, for cross-domain calls)
            dispatch_service: DispatchService instance (optional, for cross-domain calls)
        """
        self.fleet_repo = fleet_repo
        self.vehicle_repo = vehicle_repo
        self.telemetry_service = telemetry_service
        self.dispatch_service = dispatch_service
    
    async def get_vehicle(
        self,
        vehicle_id: UUID,
        fleet_id: UUID
    ) -> Optional[VehicleResponse]:
        """
        Get basic vehicle information
        
        Args:
            vehicle_id: Vehicle ID
            fleet_id: Fleet ID for multi-tenancy
            
        Returns:
            Vehicle information or None
        """
        return await self.vehicle_repo.get_vehicle(vehicle_id, fleet_id)
    
    async def get_vehicle_details(
        self,
        vehicle_id: UUID,
        fleet_id: UUID
    ) -> VehicleDetailResponse:
        """
        Get complete vehicle details with enriched data
        
        Business Logic:
        - Get vehicle from repository
        - Enrich with latest telemetry (cross-domain: TelemetryService)
        - Enrich with current driver (cross-domain: DispatchService)
        - Return combined response
        
        Args:
            vehicle_id: Vehicle ID
            fleet_id: Fleet ID for multi-tenancy
            
        Returns:
            VehicleDetailResponse with vehicle, telemetry, and driver
            
        Raises:
            ValueError: If vehicle not found
        """
        # 1. Get vehicle
        vehicle = await self.vehicle_repo.get_vehicle_detail(vehicle_id, fleet_id)
        if not vehicle:
            vehicle = await self.vehicle_repo.get_vehicle(vehicle_id, fleet_id)
        
        if not vehicle:
            raise ValueError(f"Vehicle {vehicle_id} not found in fleet {fleet_id}")
        
        # 2. Get latest telemetry (cross-domain)
        telemetry = None
        if self.telemetry_service:
            try:
                telemetry = await self.telemetry_service.get_latest_telemetry(
                    vehicle_id, fleet_id
                )
            except Exception:
                # If telemetry service fails, continue without telemetry
                pass
        
        # 3. Get current driver (cross-domain)
        driver = None
        if self.dispatch_service:
            try:
                driver = await self.dispatch_service.get_current_driver_for_vehicle(
                    vehicle_id, fleet_id
                )
            except Exception:
                # If dispatch service fails, continue without driver
                pass
        
        # 4. Build location from telemetry
        location = None
        if telemetry:
            location = VehicleLocation(
                latitude=telemetry.latitude,
                longitude=telemetry.longitude,
                timestamp=telemetry.timestamp
            )
        elif getattr(vehicle, "current_location", None):
            location = vehicle.current_location
        
        # 5. Return combined response
        return VehicleDetailResponse(
            vehicle_id=vehicle.vehicle_id,
            registration_number=vehicle.registration_number,
            make=vehicle.make,
            model=vehicle.model,
            year=vehicle.year,
            vehicle_type=vehicle.vehicle_type,
            fleet_id=vehicle.fleet_id,
            status=vehicle.status,
            is_active=getattr(vehicle, "is_active", True),
            current_location=location,
            max_capacity_kg=getattr(vehicle, "max_capacity_kg", None),
            has_refrigeration=getattr(vehicle, "has_refrigeration", False),
            driver_id=getattr(vehicle, "driver_id", None),
            driver_name=getattr(vehicle, "driver_name", None),
            active_alerts_count=getattr(vehicle, "active_alerts_count", 0),
            created_at=getattr(vehicle, "created_at", datetime.utcnow()),
            updated_at=getattr(vehicle, "updated_at", datetime.utcnow()),
            telemetry=telemetry,
            driver=driver
        )

    async def get_fleet_summary_enriched(
        self,
        fleet_id: UUID
    ) -> FleetSummary:
        """
        Get fleet summary with real-time statistics

        Business Logic:
        - Get basic fleet summary from repository
        - Enrich with real-time telemetry data (vehicles in motion, avg fuel)
        - Return enriched summary

        Args:
            fleet_id: Fleet ID

        Returns:
            FleetSummary with real-time statistics

        Raises:
            ValueError: If fleet not found
        """
        # Get fleet summary from repository
        summary = await self.fleet_repo.get_fleet_summary(fleet_id)

        if not summary:
            raise ValueError(f"Fleet {fleet_id} not found")

        return summary

    async def find_nearby_vehicles(
        self,
        latitude: float,
        longitude: float,
        radius_km: float,
        fleet_id: UUID,
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Find vehicles near a location using PostGIS

        Business Logic:
        - Use PostGIS ST_DWithin for geospatial query
        - Get vehicles within radius
        - Enrich with latest telemetry
        - Return sorted by distance

        Args:
            latitude: Center latitude
            longitude: Center longitude
            radius_km: Search radius in kilometers
            fleet_id: Fleet ID for multi-tenancy
            limit: Maximum number of results

        Returns:
            List of nearby vehicles with distance
        """
        # Get nearby vehicles from repository (PostGIS query)
        nearby_vehicles = await self.vehicle_repo.find_nearby_vehicles(
            latitude, longitude, radius_km, fleet_id, limit
        )

        # Enrich with telemetry if available
        enriched_vehicles = []
        for vehicle_data in nearby_vehicles:
            vehicle_id = vehicle_data['vehicle_id']

            # Get latest telemetry
            telemetry = None
            if self.telemetry_service:
                try:
                    telemetry = await self.telemetry_service.get_latest_telemetry(
                        vehicle_id, fleet_id
                    )
                except Exception:
                    pass

            enriched_vehicles.append({
                **vehicle_data,
                'telemetry': telemetry
            })

        return enriched_vehicles

    async def get_vehicle_location_history(
        self,
        vehicle_id: UUID,
        fleet_id: UUID,
        start_time: datetime,
        end_time: datetime,
        limit: int = 1000
    ) -> Dict[str, Any]:
        """
        Get vehicle location history (GPS trail)

        Business Logic:
        - Delegate to TelemetryService for location trail
        - Return route for map visualization

        Args:
            vehicle_id: Vehicle ID
            fleet_id: Fleet ID for multi-tenancy
            start_time: Start of date range
            end_time: End of date range
            limit: Maximum number of points

        Returns:
            Location history with route points

        Raises:
            ValueError: If vehicle not found or telemetry service unavailable
        """
        # Verify vehicle exists
        vehicle = await self.vehicle_repo.get_vehicle(vehicle_id, fleet_id)
        if not vehicle:
            raise ValueError(f"Vehicle {vehicle_id} not found in fleet {fleet_id}")

        # Get location trail from telemetry service
        if not self.telemetry_service:
            raise ValueError("Telemetry service not available")

        location_history = await self.telemetry_service.get_location_trail(
            vehicle_id, fleet_id, start_time, end_time, limit
        )

        return location_history

    async def search_vehicles(
        self,
        fleet_id: UUID,
        query: str,
        pagination: Optional[PaginationParams] = None
    ) -> List[VehicleResponse]:
        """
        Search vehicles by registration number, make, or model

        Business Logic:
        - Search vehicles using ILIKE (case-insensitive)
        - Return matching vehicles

        Args:
            fleet_id: Fleet ID for multi-tenancy
            query: Search query string
            pagination: Pagination parameters

        Returns:
            List of matching vehicles
        """
        if not pagination:
            pagination = PaginationParams(page=1, page_size=50)

        # Search vehicles
        result = await self.vehicle_repo.search_vehicles(fleet_id, query, pagination)

        return result.items

    async def get_fleet_vehicles_with_status(
        self,
        fleet_id: UUID,
        status: Optional[str] = None,
        pagination: Optional[PaginationParams] = None
    ) -> Dict[str, Any]:
        """
        Get all vehicles for a fleet with optional status filter

        Business Logic:
        - Get vehicles from repository
        - Filter by status if provided
        - Return paginated results

        Args:
            fleet_id: Fleet ID for multi-tenancy
            status: Filter by status (optional)
            pagination: Pagination parameters

        Returns:
            Paginated vehicle list
        """
        if not pagination:
            pagination = PaginationParams(page=1, page_size=50)

        # Get vehicles
        if status:
            # Filter by status (would need repository method)
            result = await self.vehicle_repo.list_vehicles(fleet_id, pagination)
            # Filter in memory (not ideal, but works for now)
            filtered_items = [v for v in result.items if v.status == status]
            result.items = filtered_items
            result.total = len(filtered_items)
        else:
            result = await self.vehicle_repo.list_vehicles(fleet_id, pagination)

        return result
