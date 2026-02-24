"""
Dispatch Domain - Repository

Contains all data access operations for:
- Driver CRUD operations
- Driver statistics and performance metrics
- Vehicle-driver assignment management
- Assignment history and tracking
"""
from typing import Optional, List, Dict, Any
from uuid import UUID
from datetime import datetime
import hashlib

from app.repositories.base import BaseRepository
from app.domains.dispatch.models import (
    DriverResponse, CreateDriverRequest, DriverStatistics,
    AssignmentResponse
)
from app.models.common import PaginationParams, PaginatedResponse, DateRangeFilter


# ============================================================================
# DRIVER REPOSITORY
# ============================================================================

class DriverRepository(BaseRepository):
    """Repository for driver operations"""
    
    def __init__(self, db, redis=None):
        """
        Initialize driver repository
        
        Args:
            db: Database connection
            redis: Redis client (optional)
        """
        super().__init__(db)
        self.redis = redis
    
    async def get_driver(self, driver_id: UUID, fleet_id: UUID) -> Optional[DriverResponse]:
        """
        Get driver by ID with multi-tenancy enforcement
        
        Args:
            driver_id: Driver ID
            fleet_id: Fleet ID for multi-tenancy
            
        Returns:
            Driver information or None if not found
        """
        query = """
            SELECT
                d.driver_id, d.name, d.phone, d.email, d.fleet_id,
                d.status, d.rating, d.total_deliveries, d.created_at, d.updated_at,
                va.vehicle_id AS current_vehicle_id
            FROM drivers d
            LEFT JOIN vehicle_assignments va ON d.driver_id = va.driver_id AND va.completed_at IS NULL
            WHERE d.driver_id = $1 AND d.fleet_id = $2
        """
        row = await self._fetchrow(query, driver_id, fleet_id)
        
        if not row:
            return None
        
        return DriverResponse(**self._record_to_dict(row))
    
    async def list_drivers(self, fleet_id: UUID, pagination: PaginationParams) -> PaginatedResponse:
        """
        List all drivers for a fleet with pagination
        
        Args:
            fleet_id: Fleet ID for multi-tenancy
            pagination: Pagination parameters
            
        Returns:
            Paginated list of drivers
        """
        query = """
            SELECT
                d.driver_id, d.name, d.phone, d.email, d.fleet_id,
                d.status, d.rating, d.total_deliveries, d.created_at, d.updated_at,
                va.vehicle_id AS current_vehicle_id
            FROM drivers d
            LEFT JOIN vehicle_assignments va ON d.driver_id = va.driver_id AND va.completed_at IS NULL
            WHERE d.fleet_id = $1
            ORDER BY d.created_at DESC
        """
        
        count_query = "SELECT COUNT(*) FROM drivers WHERE fleet_id = $1"
        
        return await self.paginate(query, count_query, [fleet_id], pagination)
    
    async def create_driver(self, data: CreateDriverRequest, fleet_id: UUID) -> DriverResponse:
        """
        Create a new driver
        
        Args:
            data: Driver creation data
            fleet_id: Fleet ID for multi-tenancy
            
        Returns:
            Created driver information
        """
        query = """
            INSERT INTO drivers (name, phone, email, fleet_id)
            VALUES ($1, $2, $3, $4)
            RETURNING driver_id, name, phone, email, fleet_id, status, rating, 
                      total_deliveries, created_at, updated_at
        """
        row = await self._fetchrow(
            query,
            data.name,
            data.phone,
            data.email,
            fleet_id
        )
        
        driver_data = self._record_to_dict(row)
        driver_data['current_vehicle_id'] = None
        
        return DriverResponse(**driver_data)
    
    async def update_driver(
        self,
        driver_id: UUID,
        fleet_id: UUID,
        updates: Dict[str, Any]
    ) -> Optional[DriverResponse]:
        """
        Update driver information
        
        Args:
            driver_id: Driver ID
            fleet_id: Fleet ID for multi-tenancy
            updates: Fields to update
            
        Returns:
            Updated driver information or None if not found
        """
        # Build dynamic UPDATE query
        set_clauses = []
        params = []
        param_idx = 1
        
        allowed_fields = ['name', 'phone', 'email', 'status', 'rating', 'total_deliveries']
        for key, value in updates.items():
            if key in allowed_fields:
                set_clauses.append(f"{key} = ${param_idx}")
                params.append(value)
                param_idx += 1
        
        if not set_clauses:
            return await self.get_driver(driver_id, fleet_id)
        
        params.extend([driver_id, fleet_id])
        query = f"""
            UPDATE drivers
            SET {', '.join(set_clauses)}, updated_at = NOW()
            WHERE driver_id = ${param_idx} AND fleet_id = ${param_idx + 1}
            RETURNING driver_id, name, phone, email, fleet_id, status, rating,
                      total_deliveries, created_at, updated_at
        """

        row = await self._fetchrow(query, *params)

        if not row:
            return None

        driver_data = self._record_to_dict(row)
        driver_data['current_vehicle_id'] = None

        return DriverResponse(**driver_data)

    async def get_available_drivers(self, fleet_id: UUID) -> List[Dict[str, Any]]:
        """
        Get drivers without current vehicle assignment

        Args:
            fleet_id: Fleet ID for multi-tenancy

        Returns:
            List of available drivers
        """
        query = """
            SELECT
                d.driver_id, d.name, d.phone, d.email, d.fleet_id,
                d.status, d.rating, d.total_deliveries, d.created_at, d.updated_at
            FROM drivers d
            LEFT JOIN vehicle_assignments va ON d.driver_id = va.driver_id AND va.completed_at IS NULL
            WHERE d.fleet_id = $1
                AND d.status = 'on_duty'
                AND va.assignment_id IS NULL
            ORDER BY d.rating DESC, d.total_deliveries DESC
        """
        rows = await self._fetch(query, fleet_id)

        return self._records_to_list(rows)

    async def get_driver_current_vehicle(
        self,
        driver_id: UUID,
        fleet_id: UUID
    ) -> Optional[Dict[str, Any]]:
        """
        Get current vehicle assigned to driver

        Args:
            driver_id: Driver ID
            fleet_id: Fleet ID for multi-tenancy

        Returns:
            Vehicle information or None if no active assignment
        """
        query = """
            SELECT v.vehicle_id, v.registration_number, v.make, v.model, v.vehicle_type
            FROM vehicles v
            JOIN vehicle_assignments va ON v.vehicle_id = va.vehicle_id
            WHERE va.driver_id = $1
                AND va.fleet_id = $2
                AND va.completed_at IS NULL
            LIMIT 1
        """
        row = await self._fetchrow(query, driver_id, fleet_id)

        if not row:
            return None

        return self._record_to_dict(row)

    async def get_driver_statistics(
        self,
        driver_id: UUID,
        fleet_id: UUID,
        date_range: DateRangeFilter
    ) -> Optional[DriverStatistics]:
        """
        Get driver performance statistics for a time period

        Args:
            driver_id: Driver ID
            fleet_id: Fleet ID for multi-tenancy
            date_range: Date range for statistics

        Returns:
            Driver statistics or None if driver not found
        """
        # First check if driver exists
        driver = await self.get_driver(driver_id, fleet_id)
        if not driver:
            return None

        query = """
            SELECT
                COUNT(DISTINCT va.assignment_id) AS total_deliveries,
                0 AS on_time_deliveries,  -- Would need delivery tracking table
                0 AS late_deliveries,
                COALESCE(SUM(vt.odometer_km), 0) AS total_distance_km,
                COALESCE(AVG(vt.speed_kmh), 0) AS avg_speed_kmh,
                COUNT(DISTINCT a.id) AS total_alerts,
                0.0 AS hours_on_duty  -- Would need time tracking
            FROM vehicle_assignments va
            LEFT JOIN vehicle_telemetry vt ON va.vehicle_id = vt.vehicle_id
                AND vt.timestamp BETWEEN va.assigned_at AND COALESCE(va.completed_at, NOW())
            LEFT JOIN vehicle_alerts a ON va.vehicle_id = a.vehicle_id
                AND a.timestamp BETWEEN va.assigned_at AND COALESCE(va.completed_at, NOW())
            WHERE va.driver_id = $1
                AND va.assigned_at >= $2
                AND va.assigned_at <= $3
        """

        row = await self._fetchrow(
            query,
            driver_id,
            date_range.start_date,
            date_range.end_date
        )

        stats_data = self._record_to_dict(row)
        stats_data['driver_id'] = driver_id
        stats_data['period_start'] = date_range.start_date
        stats_data['period_end'] = date_range.end_date
        stats_data['rating'] = driver.rating

        return DriverStatistics(**stats_data)


# ============================================================================
# ASSIGNMENT REPOSITORY
# ============================================================================

class AssignmentRepository(BaseRepository):
    """Repository for vehicle-driver assignments"""

    def __init__(self, db, redis=None):
        """
        Initialize assignment repository

        Args:
            db: Database connection
            redis: Redis client (optional)
        """
        super().__init__(db)
        self.redis = redis

    async def create_assignment(
        self,
        vehicle_id: UUID,
        driver_id: UUID,
        fleet_id: UUID,
        status: str = "pending"
    ) -> AssignmentResponse:
        """
        Create a new vehicle-driver assignment

        Args:
            vehicle_id: Vehicle ID
            driver_id: Driver ID
            fleet_id: Fleet ID for multi-tenancy (used for validation)
            status: Assignment status (default: pending)

        Returns:
            Created assignment information

        Raises:
            Exception: If vehicle or driver already has active assignment or belongs to different fleet
        """
        # Verify vehicle belongs to the fleet
        vehicle_check = await self._fetchrow(
            "SELECT fleet_id FROM vehicles WHERE vehicle_id = $1",
            vehicle_id
        )
        if not vehicle_check:
            raise Exception(f"Vehicle {vehicle_id} not found")
        if vehicle_check['fleet_id'] != fleet_id:
            raise Exception(f"Vehicle {vehicle_id} does not belong to fleet {fleet_id}")

        # Verify driver belongs to the fleet
        driver_check = await self._fetchrow(
            "SELECT fleet_id FROM drivers WHERE driver_id = $1",
            driver_id
        )
        if not driver_check:
            raise Exception(f"Driver {driver_id} not found")
        if driver_check['fleet_id'] != fleet_id:
            raise Exception(f"Driver {driver_id} does not belong to fleet {fleet_id}")

        # Check if vehicle already has active assignment
        existing_vehicle = await self.get_active_assignment_for_vehicle(vehicle_id, fleet_id)
        if existing_vehicle:
            raise Exception(f"Vehicle {vehicle_id} already has an active assignment")

        # Check if driver already has active assignment
        existing_driver = await self.get_active_assignment_for_driver(driver_id, fleet_id)
        if existing_driver:
            raise Exception(f"Driver {driver_id} already has an active assignment")

        # Create assignment (no fleet_id in assignments table)
        query = """
            INSERT INTO vehicle_assignments (vehicle_id, driver_id, status, assigned_at)
            VALUES ($1, $2, $3, NOW())
            RETURNING assignment_id, vehicle_id, driver_id, status, assigned_at, started_at, completed_at
        """
        row = await self._fetchrow(query, vehicle_id, driver_id, status)

        # Add fleet_id from vehicle for response
        result = self._record_to_dict(row)
        result['fleet_id'] = fleet_id

        return AssignmentResponse(**result)

    async def end_assignment(
        self,
        assignment_id: UUID,
        fleet_id: UUID
    ) -> Optional[AssignmentResponse]:
        """
        End an active assignment

        Args:
            assignment_id: Assignment ID
            fleet_id: Fleet ID for multi-tenancy

        Returns:
            Updated assignment information or None if not found
        """
        # Update assignment with multi-tenancy check via JOIN
        query = """
            UPDATE vehicle_assignments va
            SET completed_at = NOW()
            FROM vehicles v
            WHERE va.assignment_id = $1
                AND va.vehicle_id = v.vehicle_id
                AND v.fleet_id = $2
                AND va.completed_at IS NULL
            RETURNING va.assignment_id, va.vehicle_id, va.driver_id, va.status,
                      va.assigned_at, va.started_at, va.completed_at, v.fleet_id
        """
        row = await self._fetchrow(query, assignment_id, fleet_id)

        if not row:
            return None

        return AssignmentResponse(**self._record_to_dict(row))

    async def get_active_assignment_for_vehicle(
        self,
        vehicle_id: UUID,
        fleet_id: UUID
    ) -> Optional[AssignmentResponse]:
        """
        Get active assignment for a vehicle

        Args:
            vehicle_id: Vehicle ID
            fleet_id: Fleet ID for multi-tenancy

        Returns:
            Active assignment or None
        """
        # Join with vehicles table for multi-tenancy enforcement
        query = """
            SELECT va.assignment_id, va.vehicle_id, va.driver_id, va.status,
                   va.assigned_at, va.started_at, va.completed_at, v.fleet_id
            FROM vehicle_assignments va
            JOIN vehicles v ON va.vehicle_id = v.vehicle_id
            WHERE va.vehicle_id = $1 AND v.fleet_id = $2 AND va.completed_at IS NULL
            ORDER BY va.assigned_at DESC
            LIMIT 1
        """
        row = await self._fetchrow(query, vehicle_id, fleet_id)

        if not row:
            return None

        return AssignmentResponse(**self._record_to_dict(row))

    async def get_active_assignment_for_driver(
        self,
        driver_id: UUID,
        fleet_id: UUID
    ) -> Optional[AssignmentResponse]:
        """
        Get active assignment for a driver

        Args:
            driver_id: Driver ID
            fleet_id: Fleet ID for multi-tenancy

        Returns:
            Active assignment or None
        """
        # Join with drivers table for multi-tenancy enforcement
        query = """
            SELECT va.assignment_id, va.vehicle_id, va.driver_id, va.status,
                   va.assigned_at, va.started_at, va.completed_at, d.fleet_id
            FROM vehicle_assignments va
            JOIN drivers d ON va.driver_id = d.driver_id
            WHERE va.driver_id = $1 AND d.fleet_id = $2 AND va.completed_at IS NULL
            ORDER BY va.assigned_at DESC
            LIMIT 1
        """
        row = await self._fetchrow(query, driver_id, fleet_id)

        if not row:
            return None

        return AssignmentResponse(**self._record_to_dict(row))

    async def get_assignment_history(
        self,
        fleet_id: UUID,
        vehicle_id: Optional[UUID] = None,
        driver_id: Optional[UUID] = None,
        date_range: Optional[DateRangeFilter] = None,
        pagination: Optional[PaginationParams] = None
    ) -> PaginatedResponse:
        """
        Get assignment history with optional filters

        Args:
            fleet_id: Fleet ID for multi-tenancy
            vehicle_id: Filter by vehicle (optional)
            driver_id: Filter by driver (optional)
            date_range: Filter by date range (optional)
            pagination: Pagination parameters

        Returns:
            Paginated assignment history
        """
        # Join with vehicles for multi-tenancy enforcement
        conditions = ["v.fleet_id = $1"]
        params = [fleet_id]
        param_idx = 2

        if vehicle_id:
            conditions.append(f"va.vehicle_id = ${param_idx}")
            params.append(vehicle_id)
            param_idx += 1

        if driver_id:
            conditions.append(f"va.driver_id = ${param_idx}")
            params.append(driver_id)
            param_idx += 1

        if date_range:
            if date_range.start_date:
                conditions.append(f"va.assigned_at >= ${param_idx}")
                params.append(date_range.start_date)
                param_idx += 1
            if date_range.end_date:
                conditions.append(f"va.assigned_at <= ${param_idx}")
                params.append(date_range.end_date)
                param_idx += 1

        where_clause = " AND ".join(conditions)

        query = f"""
            SELECT va.assignment_id, va.vehicle_id, va.driver_id, va.status,
                   va.assigned_at, va.started_at, va.completed_at, v.fleet_id
            FROM vehicle_assignments va
            JOIN vehicles v ON va.vehicle_id = v.vehicle_id
            WHERE {where_clause}
            ORDER BY va.assigned_at DESC
        """

        count_query = f"""
            SELECT COUNT(*)
            FROM vehicle_assignments va
            JOIN vehicles v ON va.vehicle_id = v.vehicle_id
            WHERE {where_clause}
        """

        return await self.paginate(query, count_query, params, pagination)


# ============================================================================
# DISPATCH REPOSITORY
# ============================================================================

class DispatchRepository(BaseRepository):
    """Repository for dispatch operations"""

    _AUTO_MAKES = ("Tata", "Ashok Leyland", "Mahindra", "Eicher", "BharatBenz")
    _AUTO_MODELS = ("LPT 1613", "Dost+", "Bolero Pickup", "Pro 3015", "Bada Dost i4", "Signa 2823")
    
    def __init__(self, db, redis=None):
        """Initialize dispatch repository"""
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
    
    async def find_available_vehicles(
        self,
        latitude: float,
        longitude: float,
        fleet_id: UUID,
        radius_km: float = 50,
        vehicle_type: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Find available vehicles within radius"""
        params: List[Any] = [longitude, latitude, radius_km * 1000, fleet_id]
        vehicle_type_filter = ""
        if vehicle_type:
            params.append(vehicle_type)
            vehicle_type_filter = f"AND COALESCE(v.vehicle_type, 'truck') = ${len(params)}"

        query = f"""
            WITH latest AS (
                SELECT DISTINCT ON (t.vehicle_id)
                    t.vehicle_id,
                    t.fleet_id,
                    t.latitude,
                    t.longitude,
                    t.speed_kmh,
                    t.fuel_pct,
                    t.timestamp
                FROM vehicle_telemetry t
                WHERE t.fleet_id = $4
                    AND t.latitude IS NOT NULL
                    AND t.longitude IS NOT NULL
                ORDER BY t.vehicle_id, t.timestamp DESC
            ),
            active_assignments AS (
                SELECT vehicle_id
                FROM vehicle_assignments
                WHERE completed_at IS NULL
            )
            SELECT
                l.vehicle_id::text AS vehicle_id,
                v.registration_number,
                COALESCE(v.vehicle_type, 'truck') AS vehicle_type,
                COALESCE(v.status, CASE WHEN COALESCE(l.speed_kmh, 0) > 1 THEN 'active' ELSE 'inactive' END) AS status,
                l.fuel_pct,
                l.latitude,
                l.longitude,
                l.timestamp,
                ROUND((
                    ST_Distance(
                        ST_SetSRID(ST_MakePoint(l.longitude, l.latitude), 4326)::geography,
                        ST_SetSRID(ST_MakePoint($1, $2), 4326)::geography
                    ) / 1000.0
                )::numeric, 3) AS distance_km
            FROM latest l
            LEFT JOIN vehicles v ON v.vehicle_id = l.vehicle_id AND v.fleet_id = $4
            LEFT JOIN active_assignments aa ON aa.vehicle_id = l.vehicle_id
            WHERE aa.vehicle_id IS NULL
                {vehicle_type_filter}
                AND ST_DWithin(
                    ST_SetSRID(ST_MakePoint(l.longitude, l.latitude), 4326)::geography,
                    ST_SetSRID(ST_MakePoint($1, $2), 4326)::geography,
                    $3
                )
            ORDER BY distance_km ASC
            LIMIT 100
        """
        rows = await self._fetch(query, *params)
        items = self._records_to_list(rows)
        for row in items:
            if not row.get("registration_number"):
                row["registration_number"] = self._auto_registration_number(row.get("vehicle_id"))
            if not row.get("make") or not row.get("model"):
                make, model = self._auto_vehicle_profile(row.get("vehicle_id"))
                row["make"] = row.get("make") or make
                row["model"] = row.get("model") or model
        return items

    async def assign_vehicle(self, vehicle_id: UUID, delivery_id: str, pickup_lat: float, pickup_lon: float, delivery_lat: float, delivery_lon: float) -> Dict[str, Any]:
        """Assign vehicle to delivery"""
        vehicle = await self._fetchrow(
            """
            SELECT vehicle_id, fleet_id
            FROM vehicles
            WHERE vehicle_id = $1
            """,
            vehicle_id,
        )
        if not vehicle:
            latest = await self._fetchrow(
                """
                SELECT vehicle_id, fleet_id
                FROM vehicle_telemetry
                WHERE vehicle_id = $1
                ORDER BY timestamp DESC
                LIMIT 1
                """,
                vehicle_id,
            )
            if not latest:
                raise Exception(f"Vehicle {vehicle_id} not found in fleet vehicles or telemetry")
            make, model = self._auto_vehicle_profile(vehicle_id)
            registration = self._auto_registration_number(vehicle_id)
            inserted = await self._fetchrow(
                """
                INSERT INTO vehicles (
                    vehicle_id, fleet_id, registration_number, make, model, year, vehicle_type, status, is_active
                ) VALUES (
                    $1, $2, $3, $4, $5, 2023, 'truck', 'active', TRUE
                )
                ON CONFLICT (vehicle_id) DO UPDATE
                SET fleet_id = EXCLUDED.fleet_id
                RETURNING vehicle_id, fleet_id
                """,
                latest["vehicle_id"],
                latest["fleet_id"],
                registration,
                make,
                model,
            )
            vehicle = inserted

        in_use = await self._fetchval(
            """
            SELECT EXISTS(
                SELECT 1 FROM vehicle_assignments
                WHERE vehicle_id = $1 AND completed_at IS NULL
            )
            """,
            vehicle_id,
        )
        if in_use:
            raise Exception(f"Vehicle {vehicle_id} already has an active assignment")

        driver = await self._fetchrow(
            """
            SELECT d.driver_id
            FROM drivers d
            LEFT JOIN vehicle_assignments va
                ON va.driver_id = d.driver_id AND va.completed_at IS NULL
            WHERE d.fleet_id = $1
                AND d.status = 'on_duty'
                AND va.assignment_id IS NULL
            ORDER BY d.rating DESC, d.total_deliveries DESC, d.created_at ASC
            LIMIT 1
            """,
            vehicle["fleet_id"],
        )
        if not driver:
            raise Exception("No available on-duty driver found for this fleet")

        assignment = await self._fetchrow(
            """
            INSERT INTO vehicle_assignments (
                vehicle_id,
                driver_id,
                status,
                pickup_location,
                delivery_location,
                item_type,
                item_weight_kg,
                assigned_at
            )
            VALUES (
                $1, $2, 'pending',
                $3::jsonb,
                $4::jsonb,
                $5,
                $6,
                NOW()
            )
            RETURNING assignment_id, vehicle_id, driver_id, status, assigned_at
            """,
            vehicle_id,
            driver["driver_id"],
            {
                "lat": pickup_lat,
                "lng": pickup_lon,
                "delivery_id": delivery_id,
            },
            {
                "lat": delivery_lat,
                "lng": delivery_lon,
            },
            "delivery",
            0,
        )
        return {
            "assignment_id": str(assignment["assignment_id"]),
            "vehicle_id": str(assignment["vehicle_id"]),
            "driver_id": str(assignment["driver_id"]),
            "delivery_id": delivery_id,
            "status": assignment["status"],
            "assigned_at": assignment["assigned_at"].isoformat(),
        }
    
    async def get_active_assignments(self, fleet_id: UUID) -> List[Dict[str, Any]]:
        """Get active assignments for fleet"""
        rows = await self._fetch(
            """
            SELECT
                va.assignment_id::text AS assignment_id,
                va.vehicle_id::text AS vehicle_id,
                va.driver_id::text AS driver_id,
                va.status,
                va.pickup_location,
                va.delivery_location,
                COALESCE(va.pickup_location->>'delivery_id', '') AS delivery_id,
                va.assigned_at,
                va.started_at,
                v.registration_number,
                d.name AS driver_name
            FROM vehicle_assignments va
            JOIN vehicles v ON v.vehicle_id = va.vehicle_id
            LEFT JOIN drivers d ON d.driver_id = va.driver_id
            WHERE v.fleet_id = $1
                AND va.completed_at IS NULL
            ORDER BY va.assigned_at DESC
            LIMIT 200
            """,
            fleet_id,
        )
        return self._records_to_list(rows)
