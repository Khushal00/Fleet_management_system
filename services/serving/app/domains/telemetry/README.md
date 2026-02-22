# Telemetry Bounded Context

## Overview
The Telemetry context is responsible for reading and querying vehicle telemetry data from the TimescaleDB hypertable. This is a **READ-ONLY** context - all writes are handled by the Ingestion service.

## Current Implementation ✅

### Phase 1 & 2 (Complete)
- ✅ **Models** (`models.py`)
  - TelemetryPoint (single data point)
  - TelemetryHistoryResponse (time-series data)
  - LocationHistoryResponse (GPS trails for map visualization)
  - TelemetryAggregates (aggregated metrics)

- ✅ **Repository** (`repository.py`)
  - TelemetryRepository: READ-ONLY queries on vehicle_telemetry hypertable
  - Latest telemetry lookup
  - Telemetry history with pagination
  - Location history (GPS trails)
  - TimescaleDB time_bucket aggregations

## To Implement 📝

### Phase 3: Service Layer
Create `service.py` with business logic:

```python
class TelemetryService:
    """Telemetry business logic"""
    
    async def get_vehicle_current_state(
        self,
        vehicle_id: UUID,
        fleet_id: UUID
    ) -> VehicleCurrentState:
        """
        Get current vehicle state from Redis (fast) or DB (fallback)
        
        Business logic:
        - Try Redis first (written by ingestion service)
        - Fallback to latest telemetry from DB
        - Return enriched state with calculated fields
        """
        pass
    
    async def get_vehicle_route(
        self,
        vehicle_id: UUID,
        fleet_id: UUID,
        date_range: DateRangeFilter
    ) -> LocationHistoryResponse:
        """
        Get vehicle route for map visualization
        
        Business logic:
        - Get location history from DB
        - Calculate total distance traveled
        - Simplify route for performance (Douglas-Peucker algorithm)
        - Return GeoJSON-compatible format
        """
        pass
    
    async def get_fleet_telemetry_summary(
        self,
        fleet_id: UUID,
        interval: str = "1 hour"
    ) -> FleetTelemetrySummary:
        """
        Get aggregated telemetry for entire fleet
        
        Business logic:
        - Use TimescaleDB time_bucket for aggregation
        - Calculate fleet-wide averages
        - Identify outliers (speeding, low fuel, etc.)
        - Return summary metrics
        """
        pass
```

### Phase 4: API Endpoints
Create API routes in `services/serving/app/api/v1/endpoints/telemetry.py`:

```python
@router.get("/api/v1/telemetry/{vehicle_id}/latest", response_model=TelemetryPoint)
async def get_latest_telemetry(vehicle_id: UUID, fleet_id: UUID):
    """Get latest telemetry for a vehicle"""
    pass

@router.get("/api/v1/telemetry/{vehicle_id}/history", response_model=TelemetryHistoryResponse)
async def get_telemetry_history(
    vehicle_id: UUID,
    fleet_id: UUID,
    date_range: DateRangeFilter,
    pagination: PaginationParams
):
    """Get telemetry history with pagination"""
    pass

@router.get("/api/v1/telemetry/{vehicle_id}/route", response_model=LocationHistoryResponse)
async def get_vehicle_route(
    vehicle_id: UUID,
    fleet_id: UUID,
    date_range: DateRangeFilter
):
    """Get GPS route for map visualization"""
    pass

@router.get("/api/v1/telemetry/{vehicle_id}/aggregates", response_model=List[TelemetryAggregates])
async def get_telemetry_aggregates(
    vehicle_id: UUID,
    fleet_id: UUID,
    date_range: DateRangeFilter,
    interval: str = "1 hour"
):
    """Get aggregated telemetry using TimescaleDB time_bucket"""
    pass
```

### Phase 5: Real-time Features
- WebSocket endpoint for live telemetry streaming
- Redis Pub/Sub subscription for real-time updates
- Server-Sent Events (SSE) for dashboard updates
- Real-time fleet map with vehicle positions

### Phase 6: Advanced Features
- Telemetry anomaly detection (ML-based)
- Predictive maintenance based on telemetry patterns
- Fuel efficiency analysis
- Driver behavior scoring
- Route optimization based on historical telemetry

## Domain Boundaries

### This Context Owns:
- Telemetry data queries (READ-ONLY)
- Telemetry aggregations
- Location history
- TimescaleDB time_bucket queries

### This Context Does NOT Own:
- ❌ Telemetry writes (belongs to Ingestion service)
- ❌ Vehicle data (belongs to Fleet context)
- ❌ Alert generation (belongs to Monitoring context)
- ❌ Driver data (belongs to Dispatch context)

### Cross-Context Communication:
When implementing Phase 3+, use service layer for cross-context communication:

```python
# Example: Get vehicle with latest telemetry
class FleetService:
    def __init__(self, fleet_repo, telemetry_service):
        self.fleet_repo = fleet_repo
        self.telemetry_service = telemetry_service  # Cross-context dependency
    
    async def get_vehicle_with_telemetry(self, vehicle_id: UUID):
        vehicle = await self.fleet_repo.get_vehicle(vehicle_id)
        
        # Cross-context call to Telemetry
        telemetry = await self.telemetry_service.get_latest(vehicle_id)
        
        return {
            **vehicle.dict(),
            "current_location": telemetry.location,
            "current_fuel": telemetry.fuel_pct,
            "current_speed": telemetry.speed_kmh
        }
```

## Notes
- **READ-ONLY context** - all writes handled by Ingestion service
- Queries use TimescaleDB hypertable `vehicle_telemetry`
- All queries MUST filter by `fleet_id` for multi-tenancy
- Use TimescaleDB `time_bucket()` for efficient aggregations
- Consider Redis caching for latest telemetry (hot data)
- Vehicle IDs in telemetry table are VARCHAR (from ingestion), not UUID

