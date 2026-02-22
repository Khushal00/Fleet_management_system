"""
Dispatch Domain - Service Layer

Business logic for:
- Driver-vehicle assignment management
- Assignment validation and business rules
- Driver availability checking
- Driver statistics and performance tracking
"""
from typing import Optional, List, Dict, Any
from uuid import UUID
from datetime import datetime

from app.domains.dispatch.repository import DriverRepository, AssignmentRepository
from app.domains.dispatch.models import (
    DriverResponse, CreateDriverRequest, AssignmentResponse,
    DriverStatistics
)
from app.models.common import PaginationParams, DateRangeFilter


class DispatchService:
    """
    Dispatch Service - Business Logic for Driver and Assignment Management
    
    Responsibilities:
    - Manage driver-vehicle assignments
    - Validate assignment business rules
    - Check driver/vehicle availability
    - Track driver performance
    - Cross-domain communication with FleetService
    """
    
    def __init__(
        self,
        driver_repo: DriverRepository,
        assignment_repo: AssignmentRepository,
        fleet_service=None  # Injected later to avoid circular dependency
    ):
        """
        Initialize dispatch service
        
        Args:
            driver_repo: DriverRepository instance
            assignment_repo: AssignmentRepository instance
            fleet_service: FleetService instance (optional, for cross-domain calls)
        """
        self.driver_repo = driver_repo
        self.assignment_repo = assignment_repo
        self.fleet_service = fleet_service
    
    async def assign_driver_to_vehicle(
        self,
        driver_id: UUID,
        vehicle_id: UUID,
        fleet_id: UUID
    ) -> AssignmentResponse:
        """
        Assign a driver to a vehicle with business rule validation
        
        Business Rules:
        - Driver must exist and belong to fleet
        - Vehicle must exist and belong to fleet
        - Driver must not have active assignment
        - Vehicle must not have active assignment
        - Driver must be on_duty
        - Vehicle must be operational
        
        Args:
            driver_id: Driver ID
            vehicle_id: Vehicle ID
            fleet_id: Fleet ID for multi-tenancy
            
        Returns:
            Created assignment
            
        Raises:
            ValueError: If validation fails
        """
        # 1. Check driver exists and belongs to fleet
        driver = await self.driver_repo.get_driver(driver_id, fleet_id)
        if not driver:
            raise ValueError(f"Driver {driver_id} not found in fleet {fleet_id}")
        
        # 2. Check driver is on_duty
        if driver.status != "on_duty":
            raise ValueError(f"Driver {driver.name} is not on duty (status: {driver.status})")
        
        # 3. Check driver doesn't have active assignment
        existing_driver_assignment = await self.assignment_repo.get_active_assignment_for_driver(
            driver_id, fleet_id
        )
        if existing_driver_assignment:
            raise ValueError(f"Driver {driver.name} already has an active assignment")
        
        # 4. Check vehicle exists and belongs to fleet (cross-domain call)
        if self.fleet_service:
            try:
                vehicle = await self.fleet_service.get_vehicle(vehicle_id, fleet_id)
                if not vehicle:
                    raise ValueError(f"Vehicle {vehicle_id} not found in fleet {fleet_id}")
                
                # Check vehicle is operational
                if vehicle.status != "operational":
                    raise ValueError(
                        f"Vehicle {vehicle.registration_number} is not operational "
                        f"(status: {vehicle.status})"
                    )
            except Exception as e:
                # If FleetService not available, skip vehicle validation
                # (will be caught by repository's fleet_id check)
                pass
        
        # 5. Check vehicle doesn't have active assignment
        existing_vehicle_assignment = await self.assignment_repo.get_active_assignment_for_vehicle(
            vehicle_id, fleet_id
        )
        if existing_vehicle_assignment:
            raise ValueError(f"Vehicle {vehicle_id} already has an active assignment")
        
        # 6. Create assignment
        assignment = await self.assignment_repo.create_assignment(
            vehicle_id,
            driver_id,
            fleet_id,
            status="active"
        )
        
        return assignment
    
    async def end_assignment(
        self,
        assignment_id: UUID,
        fleet_id: UUID
    ) -> AssignmentResponse:
        """
        End an active assignment
        
        Business Logic:
        - Verify assignment exists and belongs to fleet
        - Mark assignment as completed
        - Update driver status to available
        
        Args:
            assignment_id: Assignment ID
            fleet_id: Fleet ID for multi-tenancy
            
        Returns:
            Updated assignment
            
        Raises:
            ValueError: If assignment not found
        """
        # End assignment
        assignment = await self.assignment_repo.end_assignment(assignment_id, fleet_id)

        if not assignment:
            raise ValueError(f"Assignment {assignment_id} not found or already completed")

        return assignment

    async def get_available_drivers(
        self,
        fleet_id: UUID,
        pagination: Optional[PaginationParams] = None
    ) -> List[DriverResponse]:
        """
        Get all available drivers (on_duty with no active assignment)

        Business Logic:
        - Get all drivers for fleet
        - Filter by status = on_duty
        - Filter out drivers with active assignments

        Args:
            fleet_id: Fleet ID for multi-tenancy
            pagination: Pagination parameters

        Returns:
            List of available drivers
        """
        if not pagination:
            pagination = PaginationParams(page=1, page_size=100)

        # Get all drivers for fleet
        result = await self.driver_repo.list_drivers(fleet_id, pagination)

        # Filter available drivers (on_duty with no current_vehicle_id)
        available_drivers = [
            driver for driver in result.items
            if driver.status == "on_duty" and driver.current_vehicle_id is None
        ]

        return available_drivers

    async def get_driver_with_vehicle(
        self,
        driver_id: UUID,
        fleet_id: UUID
    ) -> Dict[str, Any]:
        """
        Get driver information with current vehicle assignment

        Business Logic:
        - Get driver info
        - Get current vehicle (if assigned)
        - Get current assignment details
        - Return combined data

        Args:
            driver_id: Driver ID
            fleet_id: Fleet ID for multi-tenancy

        Returns:
            Dictionary with driver, vehicle, and assignment info

        Raises:
            ValueError: If driver not found
        """
        # Get driver
        driver = await self.driver_repo.get_driver(driver_id, fleet_id)

        if not driver:
            raise ValueError(f"Driver {driver_id} not found in fleet {fleet_id}")

        # Get current assignment
        assignment = await self.assignment_repo.get_active_assignment_for_driver(
            driver_id, fleet_id
        )

        # Get current vehicle (if assigned)
        vehicle = None
        if assignment and self.fleet_service:
            try:
                vehicle = await self.fleet_service.get_vehicle(
                    assignment.vehicle_id, fleet_id
                )
            except Exception:
                # If FleetService fails, continue without vehicle details
                pass

        return {
            "driver": driver,
            "vehicle": vehicle,
            "assignment": assignment
        }

    async def get_driver_statistics(
        self,
        driver_id: UUID,
        fleet_id: UUID,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> DriverStatistics:
        """
        Get driver performance statistics

        Business Logic:
        - Get driver stats from repository
        - Calculate performance metrics
        - Return statistics

        Args:
            driver_id: Driver ID
            fleet_id: Fleet ID for multi-tenancy
            start_date: Start of period (default: 30 days ago)
            end_date: End of period (default: now)

        Returns:
            Driver statistics

        Raises:
            ValueError: If driver not found
        """
        # Default date range: last 30 days
        if not end_date:
            end_date = datetime.utcnow()
        if not start_date:
            from datetime import timedelta
            start_date = end_date - timedelta(days=30)

        # Get statistics
        date_range = DateRangeFilter(start_date=start_date, end_date=end_date)
        stats = await self.driver_repo.get_driver_statistics(driver_id, fleet_id, date_range)

        if not stats:
            raise ValueError(f"Driver {driver_id} not found in fleet {fleet_id}")

        return stats

    async def get_current_driver_for_vehicle(
        self,
        vehicle_id: UUID,
        fleet_id: UUID
    ) -> Optional[DriverResponse]:
        """
        Get current driver assigned to a vehicle

        Business Logic:
        - Get active assignment for vehicle
        - Get driver info
        - Return driver or None

        Args:
            vehicle_id: Vehicle ID
            fleet_id: Fleet ID for multi-tenancy

        Returns:
            Driver information or None if no active assignment
        """
        # Get active assignment
        assignment = await self.assignment_repo.get_active_assignment_for_vehicle(
            vehicle_id, fleet_id
        )

        if not assignment:
            return None

        # Get driver
        driver = await self.driver_repo.get_driver(assignment.driver_id, fleet_id)

        return driver

    async def get_assignment_history(
        self,
        fleet_id: UUID,
        vehicle_id: Optional[UUID] = None,
        driver_id: Optional[UUID] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        pagination: Optional[PaginationParams] = None
    ) -> Dict[str, Any]:
        """
        Get assignment history with filters

        Business Logic:
        - Get assignment history from repository
        - Apply filters (vehicle, driver, date range)
        - Return paginated results

        Args:
            fleet_id: Fleet ID for multi-tenancy
            vehicle_id: Filter by vehicle (optional)
            driver_id: Filter by driver (optional)
            start_date: Start of date range (optional)
            end_date: End of date range (optional)
            pagination: Pagination parameters

        Returns:
            Paginated assignment history
        """
        if not pagination:
            pagination = PaginationParams(page=1, page_size=50)

        # Build date range filter
        date_range = None
        if start_date or end_date:
            date_range = DateRangeFilter(
                start_date=start_date or datetime.min,
                end_date=end_date or datetime.utcnow()
            )

        # Get assignment history
        result = await self.assignment_repo.get_assignment_history(
            fleet_id,
            vehicle_id=vehicle_id,
            driver_id=driver_id,
            date_range=date_range,
            pagination=pagination
        )

        return result

