"""
Geospatial Domain - Repository
"""
from uuid import UUID
from typing import Optional, List, Dict, Any
from datetime import datetime
from app.repositories.base import BaseRepository


class GeospatialRepository(BaseRepository):
    """Repository for geospatial queries"""

    def __init__(self, db, redis=None):
        super().__init__(db)
        self.redis = redis

    async def find_nearby_vehicles(
        self,
        latitude: float,
        longitude: float,
        radius_km: float = 50,
        fleet_id: Optional[UUID] = None,
    ) -> List[Dict[str, Any]]:
        """Find vehicles within radius of given location"""
        params: List[Any] = [longitude, latitude, radius_km * 1000]
        fleet_filter = ""
        if fleet_id:
            params.append(fleet_id)
            fleet_filter = "AND t.fleet_id = $4"

        query = f"""
            WITH latest AS (
                SELECT DISTINCT ON (vehicle_id)
                    vehicle_id, fleet_id, latitude, longitude, speed_kmh, timestamp
                FROM vehicle_telemetry t
                WHERE latitude IS NOT NULL AND longitude IS NOT NULL
                {fleet_filter}
                ORDER BY vehicle_id, timestamp DESC
            )
            SELECT
                vehicle_id::text AS vehicle_id,
                fleet_id::text AS fleet_id,
                latitude,
                longitude,
                speed_kmh,
                timestamp,
                ROUND((
                    ST_Distance(
                        ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography,
                        ST_SetSRID(ST_MakePoint($1, $2), 4326)::geography
                    ) / 1000.0
                )::numeric, 3) AS distance_km
            FROM latest
            WHERE ST_DWithin(
                ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography,
                ST_SetSRID(ST_MakePoint($1, $2), 4326)::geography,
                $3
            )
            ORDER BY distance_km ASC
            LIMIT 200
        """
        rows = await self._fetch(query, *params)
        return self._records_to_list(rows)

    async def check_geofence(
        self,
        latitude: float,
        longitude: float,
        center_latitude: float,
        center_longitude: float,
        radius_km: float,
    ) -> bool:
        """Check if location is inside geofence"""
        row = await self._fetchrow(
            """
            SELECT ST_DWithin(
                ST_SetSRID(ST_MakePoint($1, $2), 4326)::geography,
                ST_SetSRID(ST_MakePoint($3, $4), 4326)::geography,
                $5
            ) AS inside
            """,
            longitude,
            latitude,
            center_longitude,
            center_latitude,
            radius_km * 1000.0,
        )
        return bool(row["inside"]) if row else False

    async def get_vehicle_route(
        self,
        vehicle_id: UUID,
        start_time: datetime,
        end_time: datetime,
        fleet_id: Optional[UUID] = None,
    ) -> Dict[str, Any]:
        """Get vehicle route for time period"""
        params: List[Any] = [vehicle_id, start_time, end_time]
        fleet_filter = ""
        if fleet_id:
            params.append(fleet_id)
            fleet_filter = "AND fleet_id = $4"
        rows = await self._fetch(
            f"""
            SELECT latitude, longitude, timestamp, speed_kmh
            FROM vehicle_telemetry
            WHERE vehicle_id = $1
                AND timestamp BETWEEN $2 AND $3
                {fleet_filter}
                AND latitude IS NOT NULL
                AND longitude IS NOT NULL
            ORDER BY timestamp ASC
            LIMIT 5000
            """,
            *params,
        )
        segments = self._records_to_list(rows)
        distance_params: List[Any] = [vehicle_id, start_time, end_time]
        distance_fleet_filter = ""
        if fleet_id:
            distance_params.append(fleet_id)
            distance_fleet_filter = "AND fleet_id = $4"
        distance_row = await self._fetchrow(
            f"""
            WITH points AS (
                SELECT
                    ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography AS point
                FROM vehicle_telemetry
                WHERE vehicle_id = $1
                    AND timestamp BETWEEN $2 AND $3
                    {distance_fleet_filter}
                    AND latitude IS NOT NULL
                    AND longitude IS NOT NULL
                ORDER BY timestamp ASC
            ),
            hop AS (
                SELECT
                    point,
                    LAG(point) OVER () AS prev_point
                FROM points
            )
            SELECT COALESCE(SUM(ST_Distance(prev_point, point)), 0) / 1000.0 AS total_distance_km
            FROM hop
            WHERE prev_point IS NOT NULL
            """,
            *distance_params,
        )
        return {
            "vehicle_id": vehicle_id,
            "start_time": start_time,
            "end_time": end_time,
            "segments": segments,
            "total_distance_km": round(float(distance_row["total_distance_km"] or 0), 3),
        }
    
    async def get_geofences(self, tenant_id: UUID) -> List[Dict[str, Any]]:
        """Get all geofences for tenant"""
        rows = await self._fetch(
            """
            WITH recent AS (
                SELECT latitude, longitude
                FROM vehicle_telemetry
                WHERE fleet_id = $1
                  AND timestamp >= NOW() - INTERVAL '24 hours'
                  AND latitude IS NOT NULL
                  AND longitude IS NOT NULL
            )
            SELECT
                COUNT(*)::int AS points_count,
                AVG(latitude)::float AS center_latitude,
                AVG(longitude)::float AS center_longitude
            FROM recent
            """,
            tenant_id,
        )
        if not rows:
            return []
        stats = rows[0]
        points_count = int(stats.get("points_count") or 0)
        center_lat = stats.get("center_latitude")
        center_lng = stats.get("center_longitude")
        if points_count == 0 or center_lat is None or center_lng is None:
            return []

        return [{
            "geofence_id": f"{tenant_id}-ops-zone",
            "name": "Fleet Operations Zone",
            "center": {
                "latitude": round(float(center_lat), 6),
                "longitude": round(float(center_lng), 6),
            },
            "radius_km": 25.0,
            "points_count_24h": points_count,
        }]
