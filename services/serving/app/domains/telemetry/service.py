"""
Telemetry Domain - Service Layer

Business logic for:
- Telemetry data access with caching
- Location history and GPS trails
- Telemetry aggregations (TimescaleDB time_bucket)
- Vehicle health score calculation

NOTE: This is READ-ONLY. Telemetry writes are handled by the Ingestion service.
"""
from typing import Optional, List, Dict, Any
from uuid import UUID
from datetime import datetime, timedelta
import json

from app.domains.telemetry.repository import TelemetryRepository
from app.domains.telemetry.models import (
    TelemetryPoint, TelemetryHistoryResponse,
    LocationHistoryResponse, LocationHistoryPoint,
    TelemetryAggregates
)
from app.models.common import PaginationParams, DateRangeFilter


class TelemetryService:
    """
    Telemetry Service - Business Logic for Telemetry Data
    
    Responsibilities:
    - Get latest telemetry with Redis caching
    - Get telemetry history
    - Get location trails for map visualization
    - Get time-series aggregates
    - Calculate vehicle health score
    """
    
    def __init__(self, telemetry_repo: TelemetryRepository, redis=None):
        """
        Initialize telemetry service
        
        Args:
            telemetry_repo: TelemetryRepository instance
            redis: Redis client (optional, for caching)
        """
        self.telemetry_repo = telemetry_repo
        self.redis = redis
        
    async def get_latest_telemetry(
        self,
        vehicle_id: UUID,
        fleet_id: UUID
    ) -> Optional[TelemetryPoint]:
        """
        Get latest telemetry for a vehicle with Redis caching
        
        Business Logic:
        - Check Redis cache first (TTL: 1 minute)
        - If cache miss, get from database
        - Cache result in Redis
        - Return telemetry point
        
        Args:
            vehicle_id: Vehicle ID
            fleet_id: Fleet ID for multi-tenancy
            
        Returns:
            Latest telemetry point or None
        """
        cache_key = f"telemetry:latest:{vehicle_id}"
        
        # Try Redis cache first
        if self.redis:
            try:
                cached_data = await self.redis.get(cache_key)
                if cached_data:
                    # Deserialize from JSON
                    data = json.loads(cached_data.decode('utf-8'))
                    return TelemetryPoint(**data)
            except Exception:
                # If Redis fails, continue to database
                pass
        
        # Cache miss or no Redis - get from database
        telemetry = await self.telemetry_repo.get_latest_telemetry(vehicle_id, fleet_id)
        
        # Cache in Redis (TTL: 60 seconds)
        if telemetry and self.redis:
            try:
                await self.redis.setex(
                    cache_key,
                    60,  # 1 minute TTL
                    json.dumps(telemetry.model_dump(), default=str)
                )
            except Exception:
                # If Redis fails, just continue
                pass
        
        return telemetry
    
    async def get_telemetry_history(
        self,
        vehicle_id: UUID,
        fleet_id: UUID,
        start_time: datetime,
        end_time: datetime,
        pagination: Optional[PaginationParams] = None
    ) -> TelemetryHistoryResponse:
        """
        Get telemetry history for a vehicle
        
        Business Logic:
        - Validate date range (max 30 days)
        - Get telemetry points from database
        - Return structured response
        
        Args:
            vehicle_id: Vehicle ID
            fleet_id: Fleet ID for multi-tenancy
            start_time: Start of date range
            end_time: End of date range
            pagination: Pagination parameters (default: page 1, size 100)
            
        Returns:
            TelemetryHistoryResponse with data points
            
        Raises:
            ValueError: If date range is invalid or too large
        """
        # Validate date range
        if start_time >= end_time:
            raise ValueError("start_time must be before end_time")
        
        # Limit to 30 days max
        max_days = 30
        if (end_time - start_time).days > max_days:
            raise ValueError(f"Date range cannot exceed {max_days} days")
        
        # Default pagination
        if not pagination:
            pagination = PaginationParams(page=1, page_size=100)
        
        # Get telemetry history
        date_range = DateRangeFilter(start_date=start_time, end_date=end_time)
        data_points = await self.telemetry_repo.get_vehicle_telemetry_history(
            vehicle_id,
            fleet_id,
            date_range,
            pagination
        )
        
        return TelemetryHistoryResponse(
            vehicle_id=str(vehicle_id),
            start_time=start_time,
            end_time=end_time,
            data_points=data_points,
            total_points=len(data_points)
        )

    async def get_location_trail(
        self,
        vehicle_id: UUID,
        fleet_id: UUID,
        start_time: datetime,
        end_time: datetime,
        limit: int = 1000
    ) -> LocationHistoryResponse:
        """
        Get GPS location trail for map visualization

        Business Logic:
        - Get location points (lat, lon, timestamp)
        - Calculate total distance traveled
        - Return route for map rendering

        Args:
            vehicle_id: Vehicle ID
            fleet_id: Fleet ID for multi-tenancy
            start_time: Start of date range
            end_time: End of date range
            limit: Maximum number of points (default: 1000)

        Returns:
            LocationHistoryResponse with route points
        """
        # Get location history
        date_range = DateRangeFilter(start_date=start_time, end_date=end_time)
        location_points = await self.telemetry_repo.get_vehicle_location_history(
            vehicle_id,
            fleet_id,
            date_range,
            limit
        )

        # Convert to LocationHistoryPoint objects
        route = [
            LocationHistoryPoint(
                timestamp=point['timestamp'],
                latitude=point['latitude'],
                longitude=point['longitude'],
                speed_kmh=None  # Not included in location history query
            )
            for point in location_points
        ]

        # Calculate total distance (simple approximation)
        total_distance_km = self._calculate_route_distance(location_points)

        return LocationHistoryResponse(
            vehicle_id=str(vehicle_id),
            start_time=start_time,
            end_time=end_time,
            route=route,
            total_distance_km=total_distance_km,
            total_points=len(route)
        )

    async def get_telemetry_aggregates(
        self,
        vehicle_id: UUID,
        fleet_id: UUID,
        start_time: datetime,
        end_time: datetime,
        interval: str = "1 hour"
    ) -> List[TelemetryAggregates]:
        """
        Get time-series aggregates using TimescaleDB time_bucket

        Business Logic:
        - Use TimescaleDB time_bucket for efficient aggregation
        - Calculate avg/max/min for speed, fuel, engine temp
        - Return time-series data for charts

        Args:
            vehicle_id: Vehicle ID
            fleet_id: Fleet ID for multi-tenancy
            start_time: Start of date range
            end_time: End of date range
            interval: Time bucket interval (e.g., "1 hour", "15 minutes", "1 day")

        Returns:
            List of TelemetryAggregates (one per time bucket)
        """
        # Validate interval
        valid_intervals = ["15 minutes", "1 hour", "6 hours", "1 day"]
        if interval not in valid_intervals:
            raise ValueError(f"Invalid interval. Must be one of: {', '.join(valid_intervals)}")

        # Get aggregates
        date_range = DateRangeFilter(start_date=start_time, end_date=end_time)
        aggregates = await self.telemetry_repo.get_telemetry_aggregates(
            vehicle_id,
            fleet_id,
            date_range,
            interval
        )

        # Convert to TelemetryAggregates objects
        return [
            TelemetryAggregates(
                vehicle_id=str(vehicle_id),
                fleet_id=str(fleet_id),
                period_start=agg['bucket'],
                period_end=agg['bucket'] + self._parse_interval(interval),
                avg_speed_kmh=float(agg['avg_speed_kmh'] or 0),
                max_speed_kmh=float(agg['max_speed_kmh'] or 0),
                avg_fuel_pct=float(agg['avg_fuel_pct'] or 0),
                min_fuel_pct=float(agg['avg_fuel_pct'] or 0),  # Using avg as min not in query
                avg_engine_temp=float(agg['avg_engine_temp'] or 0),
                max_engine_temp=float(agg['max_engine_temp'] or 0),
                total_distance_km=float(agg['distance_km'] or 0),
                total_data_points=int(agg['data_points'] or 0)
            )
            for agg in aggregates
        ]

    async def get_vehicle_health_score(
        self,
        vehicle_id: UUID,
        fleet_id: UUID
    ) -> Dict[str, Any]:
        """
        Calculate vehicle health score based on latest telemetry

        Business Logic:
        - Get latest telemetry
        - Calculate health score (0-100) based on:
          - Fuel level (weight: 30%)
          - Engine temperature (weight: 40%)
          - Battery voltage (weight: 30%)
        - Return score + breakdown

        Args:
            vehicle_id: Vehicle ID
            fleet_id: Fleet ID for multi-tenancy

        Returns:
            Dictionary with health_score and breakdown
        """
        # Get latest telemetry
        telemetry = await self.get_latest_telemetry(vehicle_id, fleet_id)

        if not telemetry:
            return {
                "health_score": 0,
                "status": "no_data",
                "breakdown": {}
            }

        # Calculate component scores (0-100)
        fuel_score = telemetry.fuel_pct  # Already 0-100

        # Engine temp score (optimal: 80-95°C)
        if 80 <= telemetry.engine_temp_celsius <= 95:
            engine_score = 100
        elif telemetry.engine_temp_celsius < 80:
            engine_score = max(0, 100 - (80 - telemetry.engine_temp_celsius) * 2)
        else:  # > 95
            engine_score = max(0, 100 - (telemetry.engine_temp_celsius - 95) * 3)

        # Battery score (optimal: 12.4-12.8V)
        if telemetry.battery_voltage:
            if 12.4 <= telemetry.battery_voltage <= 12.8:
                battery_score = 100
            elif telemetry.battery_voltage < 12.4:
                battery_score = max(0, (telemetry.battery_voltage / 12.4) * 100)
            else:  # > 12.8
                battery_score = max(0, 100 - (telemetry.battery_voltage - 12.8) * 20)
        else:
            battery_score = 50  # Unknown, assume average

        # Weighted health score
        health_score = (
            fuel_score * 0.3 +
            engine_score * 0.4 +
            battery_score * 0.3
        )

        # Determine status
        if health_score >= 80:
            status = "excellent"
        elif health_score >= 60:
            status = "good"
        elif health_score >= 40:
            status = "fair"
        else:
            status = "poor"

        return {
            "health_score": round(health_score, 1),
            "status": status,
            "breakdown": {
                "fuel_score": round(fuel_score, 1),
                "engine_score": round(engine_score, 1),
                "battery_score": round(battery_score, 1)
            },
            "telemetry": telemetry
        }

    def _calculate_route_distance(self, location_points: List[Dict]) -> float:
        """
        Calculate total distance traveled using Haversine formula

        Args:
            location_points: List of location points with lat/lon

        Returns:
            Total distance in kilometers
        """
        if len(location_points) < 2:
            return 0.0

        from math import radians, sin, cos, sqrt, atan2

        total_distance = 0.0

        for i in range(len(location_points) - 1):
            lat1 = radians(location_points[i]['latitude'])
            lon1 = radians(location_points[i]['longitude'])
            lat2 = radians(location_points[i + 1]['latitude'])
            lon2 = radians(location_points[i + 1]['longitude'])

            # Haversine formula
            dlat = lat2 - lat1
            dlon = lon2 - lon1
            a = sin(dlat / 2)**2 + cos(lat1) * cos(lat2) * sin(dlon / 2)**2
            c = 2 * atan2(sqrt(a), sqrt(1 - a))
            distance = 6371 * c  # Earth radius in km

            total_distance += distance

        return round(total_distance, 2)

    def _parse_interval(self, interval: str) -> timedelta:
        """
        Parse interval string to timedelta

        Args:
            interval: Interval string (e.g., "1 hour", "15 minutes")

        Returns:
            timedelta object
        """
        parts = interval.split()
        value = int(parts[0])
        unit = parts[1]

        if unit.startswith("minute"):
            return timedelta(minutes=value)
        elif unit.startswith("hour"):
            return timedelta(hours=value)
        elif unit.startswith("day"):
            return timedelta(days=value)
        else:
            return timedelta(hours=1)  # Default

