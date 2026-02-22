"""
Telemetry Domain - Models

Contains all Pydantic models for:
- Telemetry data points
- Telemetry history
- Location history (GPS trails)
- Telemetry aggregates
"""
from pydantic import BaseModel, Field
from datetime import datetime
from typing import List, Optional


class TelemetryPoint(BaseModel):
    """Single telemetry data point"""
    timestamp: datetime = Field(..., description="Telemetry timestamp")
    latitude: float = Field(..., ge=-90, le=90, description="Latitude")
    longitude: float = Field(..., ge=-180, le=180, description="Longitude")
    speed_kmh: float = Field(..., ge=0, description="Speed in km/h")
    fuel_pct: float = Field(..., ge=0, le=100, description="Fuel percentage")
    engine_temp_celsius: float = Field(..., description="Engine temperature")
    battery_voltage: Optional[float] = Field(None, description="Battery voltage")
    odometer_km: Optional[float] = Field(None, description="Odometer reading")
    is_moving: Optional[bool] = Field(None, description="Whether vehicle is moving")
    engine_on: Optional[bool] = Field(None, description="Whether engine is on")
    
    class Config:
        json_schema_extra = {
            "example": {
                "timestamp": "2024-01-15T10:30:00+05:30",
                "latitude": 28.7041,
                "longitude": 77.1025,
                "speed_kmh": 65.5,
                "fuel_pct": 75.0,
                "engine_temp_celsius": 85.0,
                "battery_voltage": 12.6,
                "odometer_km": 45230.5,
                "is_moving": True,
                "engine_on": True
            }
        }


class TelemetryHistoryResponse(BaseModel):
    """Telemetry history for a vehicle"""
    vehicle_id: str = Field(..., description="Vehicle ID")
    start_time: datetime = Field(..., description="Query start time")
    end_time: datetime = Field(..., description="Query end time")
    data_points: List[TelemetryPoint] = Field(..., description="Telemetry data points")
    total_points: int = Field(..., description="Total number of data points")
    interval_seconds: Optional[int] = Field(None, description="Sampling interval in seconds")


class LocationHistoryPoint(BaseModel):
    """Location point for route visualization"""
    timestamp: datetime = Field(..., description="Timestamp")
    latitude: float = Field(..., description="Latitude")
    longitude: float = Field(..., description="Longitude")
    speed_kmh: Optional[float] = Field(None, description="Speed at this point")


class LocationHistoryResponse(BaseModel):
    """Location history (route) for a vehicle"""
    vehicle_id: str = Field(..., description="Vehicle ID")
    start_time: datetime = Field(..., description="Route start time")
    end_time: datetime = Field(..., description="Route end time")
    route: List[LocationHistoryPoint] = Field(..., description="Route points")
    total_distance_km: float = Field(..., description="Total distance traveled")
    total_points: int = Field(..., description="Total number of points")


class TelemetryAggregates(BaseModel):
    """Aggregated telemetry metrics"""
    vehicle_id: Optional[str] = Field(None, description="Vehicle ID (if single vehicle)")
    fleet_id: Optional[str] = Field(None, description="Fleet ID (if fleet-wide)")
    period_start: datetime = Field(..., description="Aggregation period start")
    period_end: datetime = Field(..., description="Aggregation period end")
    avg_speed_kmh: float = Field(..., description="Average speed")
    max_speed_kmh: float = Field(..., description="Maximum speed")
    avg_fuel_pct: float = Field(..., description="Average fuel level")
    min_fuel_pct: float = Field(..., description="Minimum fuel level")
    avg_engine_temp: float = Field(..., description="Average engine temperature")
    max_engine_temp: float = Field(..., description="Maximum engine temperature")
    total_distance_km: float = Field(..., description="Total distance traveled")
    total_data_points: int = Field(..., description="Number of data points")

