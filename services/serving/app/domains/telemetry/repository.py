"""
Telemetry Domain - Repository

Contains all data access operations for:
- Telemetry history queries (READ-ONLY from TimescaleDB hypertable)
- Location history for GPS trails
- TimescaleDB time_bucket aggregations
- Latest telemetry lookup

NOTE: This is READ-ONLY. Telemetry writes are handled by the Ingestion service.
"""
from typing import Optional, List, Dict, Any
from uuid import UUID
from datetime import datetime

from app.repositories.base import BaseRepository
from app.domains.telemetry.models import TelemetryPoint, TelemetryHistoryResponse, LocationHistoryResponse
from app.models.common import PaginationParams, DateRangeFilter


class TelemetryRepository(BaseRepository):
    """Repository for telemetry data (READ-ONLY)"""
    
    def __init__(self, db, redis=None):
        """
        Initialize telemetry repository
        
        Args:
            db: Database connection
            redis: Redis client (optional, for caching latest telemetry)
        """
        super().__init__(db)
        self.redis = redis
    
    async def get_latest_telemetry(
        self,
        vehicle_id: UUID,
        fleet_id: UUID
    ) -> Optional[TelemetryPoint]:
        """
        Get latest telemetry point for a vehicle
        
        Args:
            vehicle_id: Vehicle ID
            fleet_id: Fleet ID for multi-tenancy
            
        Returns:
            Latest telemetry point or None
        """
        query = """
            SELECT 
                timestamp, vehicle_id, fleet_id, latitude, longitude,
                speed_kmh, fuel_pct, engine_temp_celsius, battery_voltage,
                odometer_km, is_moving, engine_on
            FROM vehicle_telemetry
            WHERE vehicle_id = $1 AND fleet_id = $2
            ORDER BY timestamp DESC
            LIMIT 1
        """
        row = await self._fetchrow(query, str(vehicle_id), str(fleet_id))
        
        if not row:
            return None
        
        return TelemetryPoint(**self._record_to_dict(row))
    
    async def get_vehicle_telemetry_history(
        self,
        vehicle_id: UUID,
        fleet_id: UUID,
        date_range: DateRangeFilter,
        pagination: PaginationParams
    ) -> List[TelemetryPoint]:
        """
        Get telemetry history for a vehicle
        
        Args:
            vehicle_id: Vehicle ID
            fleet_id: Fleet ID for multi-tenancy
            date_range: Date range filter
            pagination: Pagination parameters
            
        Returns:
            List of telemetry points
        """
        query = """
            SELECT 
                timestamp, vehicle_id, fleet_id, latitude, longitude,
                speed_kmh, fuel_pct, engine_temp_celsius, battery_voltage,
                odometer_km, is_moving, engine_on
            FROM vehicle_telemetry
            WHERE vehicle_id = $1 
                AND fleet_id = $2
                AND timestamp >= $3
                AND timestamp <= $4
            ORDER BY timestamp DESC
            LIMIT $5 OFFSET $6
        """
        
        rows = await self._fetch(
            query,
            str(vehicle_id),
            str(fleet_id),
            date_range.start_date,
            date_range.end_date,
            pagination.page_size,
            pagination.offset
        )
        
        return [TelemetryPoint(**self._record_to_dict(row)) for row in rows]
    
    async def get_vehicle_location_history(
        self,
        vehicle_id: UUID,
        fleet_id: UUID,
        date_range: DateRangeFilter,
        limit: int = 1000
    ) -> List[Dict[str, Any]]:
        """
        Get GPS location trail for a vehicle (for map visualization)
        
        Args:
            vehicle_id: Vehicle ID
            fleet_id: Fleet ID for multi-tenancy
            date_range: Date range filter
            limit: Maximum number of points
            
        Returns:
            List of location points (lat, lon, timestamp)
        """
        query = """
            SELECT latitude, longitude, timestamp
            FROM vehicle_telemetry
            WHERE vehicle_id = $1 
                AND fleet_id = $2
                AND timestamp >= $3
                AND timestamp <= $4
            ORDER BY timestamp ASC
            LIMIT $5
        """
        
        rows = await self._fetch(
            query,
            str(vehicle_id),
            str(fleet_id),
            date_range.start_date,
            date_range.end_date,
            limit
        )
        
        return self._records_to_list(rows)
    
    async def get_telemetry_aggregates(
        self,
        vehicle_id: UUID,
        fleet_id: UUID,
        date_range: DateRangeFilter,
        interval: str = "1 hour"
    ) -> List[Dict[str, Any]]:
        """
        Get aggregated telemetry using TimescaleDB time_bucket
        
        Args:
            vehicle_id: Vehicle ID
            fleet_id: Fleet ID for multi-tenancy
            date_range: Date range filter
            interval: Time bucket interval (e.g., "1 hour", "15 minutes", "1 day")
            
        Returns:
            List of aggregated telemetry buckets
        """
        query = f"""
            SELECT 
                time_bucket($1, timestamp) AS bucket,
                AVG(speed_kmh) AS avg_speed_kmh,
                MAX(speed_kmh) AS max_speed_kmh,
                MIN(speed_kmh) AS min_speed_kmh,
                AVG(fuel_pct) AS avg_fuel_pct,
                AVG(engine_temp_celsius) AS avg_engine_temp,
                MAX(engine_temp_celsius) AS max_engine_temp,
                MAX(odometer_km) - MIN(odometer_km) AS distance_km,
                COUNT(*) AS data_points
            FROM vehicle_telemetry
            WHERE vehicle_id = $2
                AND fleet_id = $3
                AND timestamp >= $4
                AND timestamp <= $5
            GROUP BY bucket
            ORDER BY bucket DESC
        """
        
        rows = await self._fetch(
            query,
            interval,
            str(vehicle_id),
            str(fleet_id),
            date_range.start_date,
            date_range.end_date
        )
        
        return self._records_to_list(rows)

