"""
Fleet Management Domain - Repository

Contains all data access operations for:
- Fleet CRUD operations
- Fleet statistics and summaries
- Vehicle CRUD operations
- Vehicle state and location tracking
- PostGIS geospatial queries
"""
from typing import Optional, List, Tuple, Dict, Any
from uuid import UUID
from datetime import datetime
import json
import hashlib

from app.repositories.base import BaseRepository
from app.domains.fleet.models import (
    FleetResponse, FleetSummary, FleetStatistics, CreateFleetRequest,
    VehicleResponse, VehicleDetailResponse, VehicleState, VehicleLocation
)
from app.models.common import PaginationParams, PaginatedResponse, DateRangeFilter


# ============================================================================
# FLEET REPOSITORY
# ============================================================================

class FleetRepository(BaseRepository):
    """Repository for fleet operations"""
    
    def __init__(self, db, redis=None):
        """
        Initialize fleet repository
        
        Args:
            db: Database connection
            redis: Redis client (optional, for caching)
        """
        super().__init__(db)
        self.redis = redis
    
    async def get_fleet(self, fleet_id: UUID) -> Optional[FleetResponse]:
        """
        Get fleet by ID
        
        Args:
            fleet_id: Fleet ID
            
        Returns:
            Fleet information or None if not found
        """
        query = """
            SELECT fleet_id, fleet_name, company_name, contact_email, 
                   contact_phone, is_active, created_at
            FROM fleets
            WHERE fleet_id = $1
        """
        row = await self._fetchrow(query, fleet_id)
        
        if not row:
            return None
        
        return FleetResponse(**self._record_to_dict(row))

    async def get_all_fleets(self) -> List[FleetResponse]:
        """
        Get all fleets (for SUPER_ADMIN).
        Returns:
            List of all fleets
        """
        query = """
            SELECT fleet_id, fleet_name, company_name, contact_email,
                   contact_phone, is_active, created_at
            FROM fleets
            ORDER BY fleet_name
        """
        rows = await self._fetch(query)
        return [FleetResponse(**self._record_to_dict(row)) for row in rows]
    
    async def create_fleet(self, data: CreateFleetRequest) -> FleetResponse:
        """
        Create a new fleet
        
        Args:
            data: Fleet creation data
            
        Returns:
            Created fleet information
        """
        query = """
            INSERT INTO fleets (fleet_name, company_name, contact_email, contact_phone)
            VALUES ($1, $2, $3, $4)
            RETURNING fleet_id, fleet_name, company_name, contact_email, 
                      contact_phone, is_active, created_at
        """
        row = await self._fetchrow(
            query,
            data.fleet_name,
            data.company_name,
            data.contact_email,
            data.contact_phone
        )
        
        return FleetResponse(**self._record_to_dict(row))
    
    async def update_fleet(self, fleet_id: UUID, updates: Dict[str, Any]) -> Optional[FleetResponse]:
        """
        Update fleet information
        
        Args:
            fleet_id: Fleet ID
            updates: Fields to update
            
        Returns:
            Updated fleet information or None if not found
        """
        # Build dynamic UPDATE query
        set_clauses = []
        params = []
        param_idx = 1
        
        for key, value in updates.items():
            if key in ['fleet_name', 'company_name', 'contact_email', 'contact_phone', 'is_active']:
                set_clauses.append(f"{key} = ${param_idx}")
                params.append(value)
                param_idx += 1
        
        if not set_clauses:
            return await self.get_fleet(fleet_id)
        
        params.append(fleet_id)
        query = f"""
            UPDATE fleets
            SET {', '.join(set_clauses)}
            WHERE fleet_id = ${param_idx}
            RETURNING fleet_id, fleet_name, company_name, contact_email, 
                      contact_phone, is_active, created_at
        """
        
        row = await self._fetchrow(query, *params)
        
        if not row:
            return None
        
        # Invalidate cache
        if self.redis:
            await self.redis.delete(f"fleet:{fleet_id}:summary")
        
        return FleetResponse(**self._record_to_dict(row))
    
    async def get_fleet_summary(self, fleet_id: UUID) -> Optional[FleetSummary]:
        """
        Get fleet summary with aggregated statistics (cached)
        
        Args:
            fleet_id: Fleet ID
            
        Returns:
            Fleet summary with vehicle counts, alerts, etc.
        """
        # Try cache first
        cache_key = f"fleet:{fleet_id}:summary"
        if self.redis:
            cached = await self.redis.get(cache_key)
            if cached:
                return FleetSummary(**json.loads(cached))

        # Cache miss - query database
        query = """
            SELECT
                f.fleet_id,
                f.fleet_name,
                COUNT(DISTINCT v.vehicle_id) AS total_vehicles,
                COUNT(DISTINCT CASE WHEN v.is_active = true THEN v.vehicle_id END) AS active_vehicles,
                COUNT(DISTINCT CASE WHEN v.is_active = false THEN v.vehicle_id END) AS inactive_vehicles,
                0 AS vehicles_in_motion,  -- Will be populated from Redis in service layer
                COUNT(DISTINCT CASE WHEN a.resolved = false THEN a.id END) AS total_active_alerts,
                0.0 AS avg_fuel_level,  -- Will be populated from Redis in service layer
                COUNT(DISTINCT d.driver_id) AS total_drivers,
                COUNT(DISTINCT CASE WHEN d.status = 'on_duty' THEN d.driver_id END) AS drivers_on_duty,
                NOW() AS last_updated
            FROM fleets f
            LEFT JOIN vehicles v ON f.fleet_id = v.fleet_id
            LEFT JOIN vehicle_alerts a ON f.fleet_id = a.fleet_id
            LEFT JOIN drivers d ON f.fleet_id = d.fleet_id
            WHERE f.fleet_id = $1
            GROUP BY f.fleet_id, f.fleet_name
        """

        row = await self._fetchrow(query, fleet_id)

        if not row:
            return None

        summary = FleetSummary(**self._record_to_dict(row))

        # Cache the result
        if self.redis:
            await self.redis.setex(
                cache_key,
                60,  # TTL: 60 seconds
                json.dumps(summary.model_dump(), default=str)
            )

        return summary


# ============================================================================
# VEHICLE REPOSITORY
# ============================================================================

class VehicleRepository(BaseRepository):
    """Repository for vehicle operations"""

    _AUTO_MAKES = ("Tata", "Ashok Leyland", "Mahindra", "Eicher", "BharatBenz")
    _AUTO_MODELS = ("LPT 1613", "Dost+", "Bolero Pickup", "Pro 3015", "Bada Dost i4", "Signa 2823")

    def __init__(self, db, redis=None):
        """
        Initialize vehicle repository

        Args:
            db: Database connection
            redis: Redis client (optional, for state caching)
        """
        super().__init__(db)
        self.redis = redis

    @staticmethod
    def _short_vehicle_token(vehicle_id: Any) -> str:
        compact = str(vehicle_id or "").replace("-", "").upper()
        return compact[:6] or "000000"

    def _auto_registration_number(self, vehicle_id: Any) -> str:
        return f"FM-{self._short_vehicle_token(vehicle_id)}"

    def _auto_vehicle_profile(self, vehicle_id: Any) -> tuple[str, str]:
        digest = hashlib.sha1(str(vehicle_id or "").encode("utf-8")).digest()
        make = self._AUTO_MAKES[digest[0] % len(self._AUTO_MAKES)]
        model = self._AUTO_MODELS[digest[1] % len(self._AUTO_MODELS)]
        return make, model

    async def get_vehicle(self, vehicle_id: UUID, fleet_id: UUID) -> Optional[VehicleResponse]:
        """
        Get vehicle by ID with multi-tenancy enforcement

        Args:
            vehicle_id: Vehicle ID
            fleet_id: Fleet ID for multi-tenancy

        Returns:
            Vehicle information or None if not found
        """
        query = """
            SELECT vehicle_id, fleet_id, registration_number, make, model, year,
                   vehicle_type, status, is_active
            FROM vehicles
            WHERE vehicle_id = $1 AND fleet_id = $2
        """
        row = await self._fetchrow(query, vehicle_id, fleet_id)

        if not row:
            return None

        vehicle_data = self._record_to_dict(row)

        # Get current state from Redis
        state = await self.get_vehicle_state(vehicle_id)
        vehicle_data['current_state'] = state

        # Get current location
        location = await self.get_vehicle_location(vehicle_id, fleet_id)
        vehicle_data['current_location'] = location

        return VehicleResponse(**vehicle_data)

    async def get_vehicle_detail(self, vehicle_id: UUID, fleet_id: UUID) -> Optional[VehicleDetailResponse]:
        """
        Get detailed vehicle information including driver assignment

        Args:
            vehicle_id: Vehicle ID
            fleet_id: Fleet ID for multi-tenancy

        Returns:
            Detailed vehicle information or None if not found
        """
        query = """
            SELECT
                v.vehicle_id, v.fleet_id, v.registration_number, v.make, v.model, v.year,
                v.vehicle_type, v.status, v.is_active, v.max_capacity_kg, v.has_refrigeration,
                v.created_at, v.updated_at,
                va.driver_id,
                d.name AS driver_name,
                (SELECT COUNT(*) FROM vehicle_alerts WHERE vehicle_id = v.vehicle_id AND resolved = false) AS active_alerts_count
            FROM vehicles v
            LEFT JOIN vehicle_assignments va ON v.vehicle_id = va.vehicle_id AND va.completed_at IS NULL
            LEFT JOIN drivers d ON va.driver_id = d.driver_id
            WHERE v.vehicle_id = $1 AND v.fleet_id = $2
        """
        row = await self._fetchrow(query, vehicle_id, fleet_id)

        if not row:
            return None

        vehicle_data = self._record_to_dict(row)

        # Get current state and location
        state = await self.get_vehicle_state(vehicle_id)
        vehicle_data['current_state'] = state

        location = await self.get_vehicle_location(vehicle_id, fleet_id)
        vehicle_data['current_location'] = location

        return VehicleDetailResponse(**vehicle_data)

    async def list_vehicles(self, fleet_id: UUID, pagination: PaginationParams) -> PaginatedResponse:
        """
        List all vehicles for a fleet with pagination

        Args:
            fleet_id: Fleet ID for multi-tenancy
            pagination: Pagination parameters

        Returns:
            Paginated list of vehicles
        """
        query = """
            SELECT vehicle_id, fleet_id, registration_number, make, model, year,
                   vehicle_type, status, is_active
            FROM vehicles
            WHERE fleet_id = $1
            ORDER BY created_at DESC
        """

        count_query = "SELECT COUNT(*) FROM vehicles WHERE fleet_id = $1"

        return await self.paginate(query, count_query, [fleet_id], pagination)

    async def list_vehicles_with_live_data(
        self,
        fleet_id: UUID,
        pagination: PaginationParams,
        status: Optional[str] = None,
        search: Optional[str] = None,
        include_unregistered: bool = True,
        exclude_demo_seed: bool = True,
    ) -> PaginatedResponse:
        """
        List vehicles with latest telemetry merged in.

        When include_unregistered is true, vehicles that exist in telemetry but
        are not present in vehicles master table are also returned.
        """
        params: List[Any] = [fleet_id]
        where_clauses: List[str] = []

        if status:
            params.append(status)
            where_clauses.append(f"LOWER(vw.status) = LOWER(${len(params)})")

        if search:
            params.append(f"%{search}%")
            where_clauses.append(
                f"""(
                    CAST(vw.vehicle_id AS TEXT) ILIKE ${len(params)}
                    OR COALESCE(vw.registration_number, '') ILIKE ${len(params)}
                    OR COALESCE(vw.make, '') ILIKE ${len(params)}
                    OR COALESCE(vw.model, '') ILIKE ${len(params)}
                )"""
            )

        if not include_unregistered:
            where_clauses.append("vw.is_registered = TRUE")
        if exclude_demo_seed:
            where_clauses.append(
                "(vw.registration_number IS NULL OR vw.registration_number NOT IN ('DL01AB1234', 'DL02CD5678'))"
            )

        where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

        base_cte = """
            WITH latest AS (
                SELECT DISTINCT ON (t.vehicle_id)
                    t.vehicle_id::uuid AS vehicle_id,
                    t.fleet_id,
                    t.timestamp,
                    t.latitude,
                    t.longitude,
                    t.speed_kmh,
                    t.fuel_pct,
                    t.engine_temp_celsius,
                    t.battery_voltage,
                    t.odometer_km,
                    t.is_moving,
                    t.engine_on
                FROM vehicle_telemetry t
                WHERE t.fleet_id = $1
                ORDER BY t.vehicle_id, t.timestamp DESC
            ),
            all_ids AS (
                SELECT vehicle_id FROM latest
                UNION
                SELECT v.vehicle_id
                FROM vehicles v
                WHERE v.fleet_id = $1
            ),
            vehicle_view AS (
                SELECT
                    i.vehicle_id,
                    COALESCE(v.fleet_id, l.fleet_id) AS fleet_id,
                    v.registration_number,
                    v.make,
                    v.model,
                    v.year,
                    v.vehicle_type,
                    COALESCE(v.status, CASE WHEN COALESCE(l.is_moving, FALSE) THEN 'active' ELSE 'inactive' END) AS status,
                    COALESCE(v.is_active, TRUE) AS is_active,
                    (v.vehicle_id IS NOT NULL) AS is_registered,
                    l.timestamp AS telemetry_timestamp,
                    l.latitude,
                    l.longitude,
                    l.speed_kmh,
                    l.fuel_pct,
                    l.engine_temp_celsius,
                    l.battery_voltage,
                    l.odometer_km,
                    l.is_moving,
                    l.engine_on
                FROM all_ids i
                LEFT JOIN vehicles v
                    ON v.vehicle_id = i.vehicle_id AND v.fleet_id = $1
                LEFT JOIN latest l
                    ON l.vehicle_id = i.vehicle_id
            )
        """

        count_query = f"""
            {base_cte}
            SELECT COUNT(*)::int
            FROM vehicle_view vw
            {where_sql}
        """
        total = await self._fetchval(count_query, *params)
        total = int(total or 0)

        items_query = f"""
            {base_cte}
            SELECT
                vw.vehicle_id, vw.fleet_id, vw.registration_number, vw.make, vw.model,
                vw.year, vw.vehicle_type, vw.status, vw.is_active,
                vw.is_registered,
                vw.latitude, vw.longitude, vw.telemetry_timestamp,
                vw.speed_kmh, vw.fuel_pct, vw.engine_temp_celsius,
                vw.battery_voltage, vw.odometer_km, vw.is_moving, vw.engine_on
            FROM vehicle_view vw
            {where_sql}
            ORDER BY COALESCE(vw.telemetry_timestamp, NOW()) DESC, vw.vehicle_id
            LIMIT {pagination.limit}
            OFFSET {pagination.offset}
        """
        rows = await self._fetch(items_query, *params)

        items: List[Dict[str, Any]] = []
        for row in rows:
            data = self._record_to_dict(row)

            if not data.get("registration_number"):
                data["registration_number"] = self._auto_registration_number(data.get("vehicle_id"))
            if not data.get("make") or not data.get("model"):
                auto_make, auto_model = self._auto_vehicle_profile(data.get("vehicle_id"))
                data["make"] = data.get("make") or auto_make
                data["model"] = data.get("model") or auto_model
            if data.get("year") is None:
                data["year"] = 2023
            if not data.get("vehicle_type"):
                data["vehicle_type"] = "truck"

            if data.get("latitude") is not None and data.get("longitude") is not None and data.get("telemetry_timestamp"):
                data["current_location"] = VehicleLocation(
                    latitude=float(data["latitude"]),
                    longitude=float(data["longitude"]),
                    timestamp=data["telemetry_timestamp"],
                )
            else:
                data["current_location"] = None

            if data.get("telemetry_timestamp"):
                data["current_state"] = VehicleState(
                    speed_kmh=float(data.get("speed_kmh") or 0),
                    fuel_pct=float(data.get("fuel_pct") or 0),
                    engine_temp_celsius=float(data.get("engine_temp_celsius") or 0),
                    battery_voltage=float(data.get("battery_voltage") or 0),
                    odometer_km=float(data.get("odometer_km") or 0),
                    is_moving=bool(data.get("is_moving")),
                    engine_on=bool(data.get("engine_on")),
                    timestamp=data["telemetry_timestamp"],
                )
            else:
                data["current_state"] = None

            for field in (
                "latitude",
                "longitude",
                "telemetry_timestamp",
                "speed_kmh",
                "fuel_pct",
                "engine_temp_celsius",
                "battery_voltage",
                "odometer_km",
                "is_moving",
                "engine_on",
                "is_registered",
            ):
                data.pop(field, None)

            items.append(VehicleResponse(**data).model_dump())

        return PaginatedResponse(
            items=items,
            total=total,
            page=pagination.page,
            limit=pagination.limit,
            total_pages=(total + pagination.limit - 1) // pagination.limit if total else 0,
        )

    async def get_vehicle_state(self, vehicle_id: UUID) -> Optional[VehicleState]:
        """
        Get current vehicle state from Redis (falls back to DB)

        Args:
            vehicle_id: Vehicle ID

        Returns:
            Current vehicle state or None
        """
        if not self.redis:
            return None

        # Try Redis first
        cache_key = f"vehicle:{vehicle_id}:state"
        cached = await self.redis.hgetall(cache_key)

        if cached:
            # Convert bytes to proper types
            return VehicleState(
                speed_kmh=float(cached.get('speed_kmh', 0)),
                fuel_pct=float(cached.get('fuel_pct', 0)),
                engine_temp_celsius=float(cached.get('engine_temp_celsius', 0)),
                battery_voltage=float(cached.get('battery_voltage', 0)),
                odometer_km=float(cached.get('odometer_km', 0)),
                is_moving=cached.get('is_moving', 'false').lower() == 'true',
                engine_on=cached.get('engine_on', 'false').lower() == 'true',
                timestamp=datetime.fromisoformat(cached['timestamp'])
            )

        # Fallback to latest telemetry from DB
        query = """
            SELECT speed_kmh, fuel_pct, engine_temp_celsius, battery_voltage,
                   odometer_km, is_moving, engine_on, timestamp
            FROM vehicle_telemetry
            WHERE vehicle_id = $1
            ORDER BY timestamp DESC
            LIMIT 1
        """
        row = await self._fetchrow(query, str(vehicle_id))

        if not row:
            return None

        return VehicleState(**self._record_to_dict(row))

    async def get_vehicle_location(self, vehicle_id: UUID, fleet_id: UUID) -> Optional[VehicleLocation]:
        """
        Get current vehicle location

        Args:
            vehicle_id: Vehicle ID
            fleet_id: Fleet ID for multi-tenancy

        Returns:
            Current location or None
        """
        query = """
            SELECT latitude, longitude, timestamp
            FROM vehicle_telemetry
            WHERE vehicle_id = $1 AND fleet_id = $2
            ORDER BY timestamp DESC
            LIMIT 1
        """
        row = await self._fetchrow(query, str(vehicle_id), str(fleet_id))

        if not row:
            return None

        return VehicleLocation(**self._record_to_dict(row))

    async def find_vehicles_near_point(
        self,
        fleet_id: UUID,
        latitude: float,
        longitude: float,
        radius_km: float,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """
        Find vehicles within radius of a point using PostGIS

        Args:
            fleet_id: Fleet ID for multi-tenancy
            latitude: Center point latitude
            longitude: Center point longitude
            radius_km: Search radius in kilometers
            limit: Maximum number of results

        Returns:
            List of vehicles with distance, sorted by distance
        """
        query = """
            SELECT DISTINCT ON (vt.vehicle_id)
                v.vehicle_id,
                v.registration_number,
                v.vehicle_type,
                v.status,
                vt.latitude,
                vt.longitude,
                vt.timestamp,
                ST_Distance(
                    vt.location_point,
                    ST_MakePoint($2, $1)::geography
                ) / 1000 AS distance_km
            FROM vehicle_telemetry vt
            JOIN vehicles v ON vt.vehicle_id::uuid = v.vehicle_id
            WHERE vt.fleet_id = $3
                AND ST_DWithin(
                    vt.location_point,
                    ST_MakePoint($2, $1)::geography,
                    $4 * 1000  -- Convert km to meters
                )
            ORDER BY vt.vehicle_id, vt.timestamp DESC, distance_km
            LIMIT $5
        """

        rows = await self._fetch(
            query,
            latitude,
            longitude,
            str(fleet_id),
            radius_km,
            limit
        )

        return self._records_to_list(rows)

    async def find_vehicles_in_polygon(
        self,
        fleet_id: UUID,
        polygon_coords: List[Tuple[float, float]]
    ) -> List[Dict[str, Any]]:
        """
        Find vehicles within a polygon (geofencing) using PostGIS

        Args:
            fleet_id: Fleet ID for multi-tenancy
            polygon_coords: List of (latitude, longitude) tuples defining polygon

        Returns:
            List of vehicles inside the polygon
        """
        # Build WKT polygon string: POLYGON((lon1 lat1, lon2 lat2, ...))
        # Note: PostGIS uses (longitude, latitude) order
        coords_str = ', '.join([f"{lon} {lat}" for lat, lon in polygon_coords])
        # Close the polygon by repeating first point
        first_lat, first_lon = polygon_coords[0]
        coords_str += f", {first_lon} {first_lat}"

        query = f"""
            SELECT DISTINCT ON (vt.vehicle_id)
                v.vehicle_id,
                v.registration_number,
                v.vehicle_type,
                v.status,
                vt.latitude,
                vt.longitude,
                vt.timestamp
            FROM vehicle_telemetry vt
            JOIN vehicles v ON vt.vehicle_id::uuid = v.vehicle_id
            WHERE vt.fleet_id = $1
                AND ST_Within(
                    vt.location_point,
                    ST_GeomFromText('POLYGON(({coords_str}))', 4326)::geography
                )
            ORDER BY vt.vehicle_id, vt.timestamp DESC
        """

        rows = await self._fetch(query, str(fleet_id))

        return self._records_to_list(rows)

    async def get_all_vehicle_locations(self, fleet_id: UUID) -> List[Dict[str, Any]]:
        """
        Get latest location for all vehicles in fleet (for map view)

        Args:
            fleet_id: Fleet ID for multi-tenancy

        Returns:
            List of vehicle locations
        """
        # Try cache first
        cache_key = f"fleet:{fleet_id}:locations"
        if self.redis:
            cached = await self.redis.get(cache_key)
            if cached:
                return json.loads(cached)

        query = """
            SELECT DISTINCT ON (vt.vehicle_id)
                v.vehicle_id,
                v.registration_number,
                v.vehicle_type,
                v.status,
                vt.latitude,
                vt.longitude,
                vt.timestamp
            FROM vehicle_telemetry vt
            JOIN vehicles v ON vt.vehicle_id::uuid = v.vehicle_id
            WHERE vt.fleet_id = $1 AND v.is_active = true
            ORDER BY vt.vehicle_id, vt.timestamp DESC
        """

        rows = await self._fetch(query, str(fleet_id))
        locations = self._records_to_list(rows)

        # Cache the result
        if self.redis:
            await self.redis.setex(
                cache_key,
                30,  # TTL: 30 seconds
                json.dumps(locations, default=str)
            )

        return locations
