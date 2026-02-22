# Dispatch Bounded Context

## Overview
The Dispatch context is responsible for managing drivers, vehicle-driver assignments, and intelligent vehicle matching for delivery operations.

## Current Implementation ✅

### Phase 1 & 2 (Complete)
- ✅ **Models** (`models.py`)
  - Driver models (DriverResponse, CreateDriverRequest, DriverStatistics)
  - Assignment models (AssignmentResponse, UpdateAssignmentStatusRequest)
  - Dispatch models (FindVehiclesRequest, VehicleMatch, AssignVehicleRequest)

- ✅ **Repository** (`repository.py`)
  - DriverRepository: CRUD operations, available drivers, driver statistics
  - AssignmentRepository: Create/end assignments, active assignment lookups, assignment history
  - Multi-tenancy enforcement via JOINs with vehicles/drivers tables

## To Implement 📝

### Phase 3: Service Layer
Create `service.py` with business logic:

```python
class DispatchService:
    """Dispatch business logic"""
    
    async def find_best_vehicle_for_delivery(
        self,
        request: FindVehiclesRequest,
        fleet_id: UUID
    ) -> List[VehicleMatch]:
        """
        Find and rank vehicles for a delivery request
        
        Business logic:
        - Get vehicles near delivery location (PostGIS query)
        - Filter by capacity requirements
        - Filter by vehicle type (refrigeration if needed)
        - Calculate match score based on:
          * Distance (closer = better)
          * Fuel level (higher = better)
          * Driver rating (higher = better)
          * Urgency (critical = prioritize closest)
        - Return ranked list
        """
        pass
    
    async def assign_vehicle_to_delivery(
        self,
        request: AssignVehicleRequest,
        fleet_id: UUID
    ) -> AssignmentResponse:
        """
        Assign a vehicle and driver to a delivery
        
        Business logic:
        - Validate vehicle availability
        - Validate driver availability
        - Check capacity requirements
        - Create assignment
        - Update driver status to 'on_duty'
        - Publish 'AssignmentCreated' event (Phase 5)
        """
        pass
    
    async def complete_delivery(
        self,
        assignment_id: UUID,
        fleet_id: UUID
    ) -> AssignmentResponse:
        """
        Complete a delivery assignment
        
        Business logic:
        - End assignment
        - Update driver total_deliveries count
        - Update driver status
        - Calculate delivery metrics
        - Publish 'DeliveryCompleted' event (Phase 5)
        """
        pass
```

### Phase 4: API Endpoints
Create API routes in `services/serving/app/api/v1/endpoints/dispatch.py`:

```python
@router.post("/api/v1/drivers", response_model=DriverResponse)
async def create_driver(data: CreateDriverRequest):
    """Register a new driver"""
    pass

@router.get("/api/v1/drivers/{driver_id}", response_model=DriverResponse)
async def get_driver(driver_id: UUID, fleet_id: UUID):
    """Get driver details"""
    pass

@router.get("/api/v1/drivers/available", response_model=List[DriverResponse])
async def get_available_drivers(fleet_id: UUID):
    """Get drivers available for assignment"""
    pass

@router.post("/api/v1/dispatch/find-vehicles", response_model=List[VehicleMatch])
async def find_vehicles(request: FindVehiclesRequest):
    """Find best vehicles for a delivery"""
    pass

@router.post("/api/v1/dispatch/assign", response_model=AssignmentResponse)
async def assign_vehicle(request: AssignVehicleRequest):
    """Assign vehicle to delivery"""
    pass

@router.post("/api/v1/assignments/{assignment_id}/complete", response_model=AssignmentResponse)
async def complete_assignment(assignment_id: UUID, fleet_id: UUID):
    """Complete a delivery assignment"""
    pass

@router.get("/api/v1/assignments/history", response_model=PaginatedResponse)
async def get_assignment_history(
    fleet_id: UUID,
    vehicle_id: Optional[UUID] = None,
    driver_id: Optional[UUID] = None,
    date_range: Optional[DateRangeFilter] = None
):
    """Get assignment history with filters"""
    pass
```

### Phase 5: Real-time Features
- WebSocket endpoint for live driver tracking
- Real-time assignment status updates
- Driver location updates from mobile app
- Push notifications for new assignments

### Phase 6: Advanced Features
- Intelligent routing optimization
- Multi-stop delivery planning
- Driver performance analytics
- Predictive assignment (ML-based matching)
- Dynamic pricing based on demand

## Domain Boundaries

### This Context Owns:
- Driver data (drivers table)
- Assignment data (vehicle_assignments table)
- Driver performance metrics
- Assignment history
- Dispatch logic (vehicle matching, assignment creation)

### This Context Does NOT Own:
- ❌ Vehicle data (belongs to Fleet context)
- ❌ Telemetry data (belongs to Telemetry context)
- ❌ Alerts (belongs to Monitoring context)
- ❌ User authentication (belongs to Identity context)

### Cross-Context Communication:
When implementing Phase 3+, use service layer for cross-context communication:

```python
# Example: Find vehicles with real-time telemetry
class DispatchService:
    def __init__(self, assignment_repo, fleet_service, telemetry_service):
        self.assignment_repo = assignment_repo
        self.fleet_service = fleet_service  # Cross-context dependency
        self.telemetry_service = telemetry_service  # Cross-context dependency
    
    async def find_best_vehicle(self, request: FindVehiclesRequest):
        # Get vehicles from Fleet context
        vehicles = await self.fleet_service.find_vehicles_near_point(
            request.delivery_location,
            request.radius_km
        )
        
        # Enrich with real-time data from Telemetry context
        for vehicle in vehicles:
            telemetry = await self.telemetry_service.get_latest(vehicle.vehicle_id)
            vehicle.current_fuel_pct = telemetry.fuel_level_pct
            vehicle.current_location = telemetry.location
        
        # Calculate match scores (Dispatch logic)
        return self._rank_vehicles(vehicles, request)
```

## Notes
- All queries MUST filter by `fleet_id` for multi-tenancy
- `vehicle_assignments` table does NOT have `fleet_id` column - must JOIN with vehicles/drivers
- Assignment business rules: one vehicle per assignment, one driver per assignment
- Driver statistics require telemetry data (cross-context query)

