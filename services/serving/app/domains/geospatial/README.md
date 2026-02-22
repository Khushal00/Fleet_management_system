# Geospatial Bounded Context

## Overview
The Geospatial context will be responsible for location-based services, geofencing, proximity searches, and route optimization using PostGIS. This is a **FUTURE** context to be implemented in Phase 3+.

## Current Implementation ❌

### Phase 1 & 2
- ❌ Not yet implemented
- This domain is currently empty
- Geospatial queries are currently in VehicleRepository (Fleet context)

## To Implement 📝

### Phase 3: Geospatial Foundation

#### Models (`models.py`):
```python
class Point(BaseModel):
    """Geographic point (latitude, longitude)"""
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)

class Polygon(BaseModel):
    """Geographic polygon (geofence)"""
    coordinates: List[Point]
    name: str
    description: Optional[str]

class Geofence(BaseModel):
    """Geofence definition"""
    geofence_id: UUID
    fleet_id: UUID
    name: str
    polygon: Polygon
    is_active: bool
    created_at: datetime

class ProximitySearchRequest(BaseModel):
    """Request for proximity search"""
    center: Point
    radius_meters: float
    vehicle_types: Optional[List[str]]
    only_available: bool = True

class VehicleProximity(BaseModel):
    """Vehicle with distance from search point"""
    vehicle_id: UUID
    vehicle_name: str
    current_location: Point
    distance_meters: float
    is_available: bool
```

#### Repository (`repository.py`):
```python
class GeospatialRepository(BaseRepository):
    """Repository for geospatial operations using PostGIS"""
    
    async def find_vehicles_near_point(
        self,
        fleet_id: UUID,
        center: Point,
        radius_meters: float
    ) -> List[VehicleProximity]:
        """
        Find vehicles within radius of a point
        
        Uses PostGIS ST_DWithin for efficient proximity search
        """
        query = """
            SELECT 
                v.vehicle_id,
                v.vehicle_name,
                ST_Y(v.current_location::geometry) as latitude,
                ST_X(v.current_location::geometry) as longitude,
                ST_Distance(
                    v.current_location::geography,
                    ST_SetSRID(ST_MakePoint($2, $3), 4326)::geography
                ) as distance_meters
            FROM vehicles v
            WHERE v.fleet_id = $1
            AND ST_DWithin(
                v.current_location::geography,
                ST_SetSRID(ST_MakePoint($2, $3), 4326)::geography,
                $4
            )
            ORDER BY distance_meters
        """
        pass
    
    async def find_vehicles_in_polygon(
        self,
        fleet_id: UUID,
        polygon: Polygon
    ) -> List[VehicleResponse]:
        """
        Find vehicles inside a polygon (geofence)
        
        Uses PostGIS ST_Within for polygon containment
        """
        pass
    
    async def create_geofence(
        self,
        fleet_id: UUID,
        geofence: Geofence
    ) -> Geofence:
        """
        Create a geofence
        
        Stores polygon as PostGIS geometry
        """
        pass
    
    async def check_geofence_violations(
        self,
        fleet_id: UUID
    ) -> List[GeofenceViolation]:
        """
        Check if any vehicles are outside their assigned geofences
        
        Uses PostGIS ST_Within to check containment
        """
        pass
```

### Phase 4: Route Optimization

#### Features:
- **Route Planning**
  - Calculate optimal route between multiple points
  - Consider traffic, distance, time
  - Multi-stop route optimization

- **Distance Calculations**
  - Haversine distance (great circle)
  - Road distance (using external API)
  - Travel time estimation

- **Geofencing**
  - Create/update/delete geofences
  - Real-time geofence violation detection
  - Geofence entry/exit events

### Phase 5: Advanced Geospatial

#### Features:
- **Heat Maps**
  - Vehicle density heat maps
  - Alert density heat maps
  - Traffic pattern analysis

- **Clustering**
  - Vehicle clustering for map visualization
  - Delivery zone clustering
  - Service area optimization

- **Route History Analysis**
  - Route replay
  - Route deviation detection
  - Route efficiency scoring

## Domain Boundaries

### This Context Will Own:
- Geofence data (geofences table)
- Proximity searches (PostGIS queries)
- Route calculations
- Geospatial analytics
- Location-based queries

### This Context Will NOT Own:
- ❌ Vehicle data (belongs to Fleet context)
- ❌ Telemetry data (belongs to Telemetry context)
- ❌ Real-time location updates (belongs to Ingestion service)

### Cross-Context Communication:
When implementing Phase 3+, use service layer for cross-context communication:

```python
# Example: Find nearest available vehicle
class DispatchService:
    def __init__(self, assignment_repo, geospatial_service):
        self.assignment_repo = assignment_repo
        self.geospatial_service = geospatial_service  # Cross-context dependency
    
    async def find_nearest_vehicle_for_delivery(
        self,
        fleet_id: UUID,
        delivery_location: Point
    ) -> VehicleMatch:
        # Cross-context call to Geospatial
        nearby_vehicles = await self.geospatial_service.find_vehicles_near_point(
            fleet_id,
            delivery_location,
            radius_meters=5000
        )
        
        # Filter for available vehicles (Dispatch logic)
        available = [v for v in nearby_vehicles if v.is_available]
        
        return available[0] if available else None
```

## Notes
- Uses PostGIS extension for efficient geospatial queries
- All coordinates use WGS84 (SRID 4326)
- Distance calculations use geography type (meters on earth surface)
- Consider spatial indexes for performance (GIST indexes)
- Geofence queries may be expensive - use caching
- Current location stored in vehicles table (Fleet context)
- Location history stored in vehicle_telemetry (Telemetry context)

