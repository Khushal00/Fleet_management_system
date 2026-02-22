# Fleet Management Bounded Context

## Overview
The Fleet Management context is responsible for managing fleets and vehicles, including their lifecycle, capacity tracking, and status management.

## Current Implementation ✅

### Phase 1 & 2 (Complete)
- ✅ **Models** (`models.py`)
  - Fleet models (FleetResponse, FleetSummary, FleetStatistics)
  - Vehicle models (VehicleResponse, VehicleDetailResponse, VehicleState, VehicleLocation)
  - Request/Response DTOs

- ✅ **Repository** (`repository.py`)
  - FleetRepository: CRUD operations, fleet summary with caching
  - VehicleRepository: CRUD operations, state management, geospatial queries
  - PostGIS integration for proximity searches and geofencing

## To Implement 📝

### Phase 3: Service Layer
Create `service.py` with business logic:

```python
class FleetService:
    """Fleet business logic"""
    
    async def calculate_fleet_capacity(self, fleet_id: UUID) -> FleetCapacity:
        """Calculate total and available capacity across fleet"""
        # Business logic:
        # - Get all vehicles
        # - Sum max_capacity_kg
        # - Subtract assigned capacity
        # - Return available capacity
        pass
    
    async def check_vehicle_availability(
        self, 
        vehicle_id: UUID,
        required_capacity_kg: float,
        requires_refrigeration: bool
    ) -> bool:
        """Check if vehicle meets requirements and is available"""
        # Business logic:
        # - Check vehicle specs (capacity, refrigeration)
        # - Check if vehicle is assigned
        # - Check vehicle status (active, not in maintenance)
        # - Return availability
        pass
    
    async def get_fleet_summary_enriched(self, fleet_id: UUID) -> FleetSummary:
        """Get fleet summary with real-time data from Redis"""
        # Business logic:
        # - Get summary from repository
        # - Enrich with Redis data (vehicles_in_motion, avg_fuel_level)
        # - Return enriched summary
        pass
```

### Phase 4: API Endpoints
Create API routes in `services/serving/app/api/v1/endpoints/fleets.py`:

```python
@router.post("/api/v1/fleets", response_model=FleetResponse)
async def create_fleet(data: CreateFleetRequest):
    """Create a new fleet"""
    pass

@router.get("/api/v1/fleets/{fleet_id}", response_model=FleetResponse)
async def get_fleet(fleet_id: UUID):
    """Get fleet by ID"""
    pass

@router.get("/api/v1/fleets/{fleet_id}/summary", response_model=FleetSummary)
async def get_fleet_summary(fleet_id: UUID):
    """Get fleet summary with statistics"""
    pass

@router.post("/api/v1/vehicles", response_model=VehicleResponse)
async def create_vehicle(data: CreateVehicleRequest):
    """Register a new vehicle"""
    pass

@router.get("/api/v1/vehicles/{vehicle_id}", response_model=VehicleDetailResponse)
async def get_vehicle(vehicle_id: UUID, fleet_id: UUID):
    """Get vehicle details"""
    pass

@router.get("/api/v1/vehicles/nearby", response_model=List[VehicleResponse])
async def find_nearby_vehicles(
    latitude: float,
    longitude: float,
    radius_km: float,
    fleet_id: UUID
):
    """Find vehicles near a location (PostGIS)"""
    pass
```

### Phase 5: Real-time Features
- WebSocket endpoint for live vehicle tracking
- Real-time fleet dashboard updates
- Live vehicle state updates from Redis Pub/Sub

### Phase 6: Advanced Features
- Vehicle maintenance scheduling
- Fleet optimization algorithms
- Predictive maintenance based on telemetry
- Route optimization integration

## Domain Boundaries

### This Context Owns:
- Fleet data (fleets table)
- Vehicle data (vehicles table)
- Vehicle specifications (capacity, refrigeration, etc.)
- Vehicle status (active, inactive, maintenance)

### This Context Does NOT Own:
- ❌ Driver data (belongs to Dispatch context)
- ❌ Assignments (belongs to Dispatch context)
- ❌ Telemetry data (belongs to Telemetry context)
- ❌ Alerts (belongs to Monitoring context)
- ❌ User authentication (belongs to Identity context)

### Cross-Context Communication:
When implementing Phase 3+, use service layer for cross-context communication:

```python
# Example: Get vehicle with driver info
class FleetService:
    def __init__(self, fleet_repo, dispatch_service):
        self.fleet_repo = fleet_repo
        self.dispatch_service = dispatch_service  # Cross-context dependency
    
    async def get_vehicle_with_driver(self, vehicle_id: UUID):
        vehicle = await self.fleet_repo.get_vehicle(vehicle_id)
        # Cross-context call
        driver = await self.dispatch_service.get_assigned_driver(vehicle_id)
        return {**vehicle, "driver": driver}
```

## Testing Strategy

### Unit Tests (Phase 3)
- Test service layer business logic
- Mock repository dependencies
- Test capacity calculations
- Test availability checks

### Integration Tests (Phase 4)
- Test API endpoints
- Test database operations
- Test Redis caching
- Test PostGIS queries

### Example Test:
```python
async def test_calculate_fleet_capacity():
    # Given: Fleet with 3 vehicles (1000kg, 500kg, 2000kg)
    # When: Calculate capacity
    # Then: Total capacity = 3500kg
    pass
```

## Performance Considerations

### Caching Strategy:
- Fleet summary: 60 seconds TTL
- Vehicle locations: 30 seconds TTL
- Vehicle state: Real-time from Redis

### Database Indexes:
- `vehicles.fleet_id` (multi-tenancy)
- `vehicles.status` (filtering)
- `vehicle_telemetry.location_point` (PostGIS GIST index)

## Notes
- All queries MUST filter by `fleet_id` for multi-tenancy
- Vehicle state comes from Redis (written by ingestion service)
- PostGIS queries use geography type for accurate distance calculations
- Geospatial features will be extracted to Geospatial context in future

