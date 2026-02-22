"""
Pydantic models for telemetry data validation
"""
from uuid import UUID
from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional


class LocationData(BaseModel):
    """GPS location data"""
    latitude: float = Field(..., ge=-90, le=90, description="Latitude in degrees")
    longitude: float = Field(..., ge=-180, le=180, description="Longitude in degrees")


class VehicleStateData(BaseModel):
    """Vehicle state data"""
    speed_kmh: float = Field(..., ge=0, description="Speed in km/h")
    fuel_pct: float = Field(..., ge=0, le=100, description="Fuel percentage")
    engine_temp_celsius: float = Field(..., description="Engine temperature in Celsius")
    battery_voltage: float = Field(..., description="Battery voltage")
    odometer_km: float = Field(..., ge=0, description="Odometer reading in km")
    is_moving: bool = Field(..., description="Whether vehicle is moving")
    engine_on: bool = Field(..., description="Whether engine is on")


class TelemetryPayload(BaseModel):
    """Complete telemetry payload from vehicle. vehicle_id and fleet_id must be UUIDs for consistency with serving layer."""
    timestamp: datetime = Field(..., description="Telemetry timestamp")
    vehicle_id: UUID = Field(..., description="Unique vehicle identifier (UUID)")
    fleet_id: UUID = Field(..., description="Fleet identifier (UUID)")
    location: LocationData = Field(..., description="GPS location")
    vehicle_state: VehicleStateData = Field(..., description="Vehicle state")

    class Config:
        json_schema_extra = {
            "example": {
                "timestamp": "2024-01-15T10:30:00+05:30",
                "vehicle_id": "550e8400-e29b-41d4-a716-446655440000",
                "fleet_id": "6ba7b810-9dad-11d1-80b4-00c04fd430c8",
                "location": {
                    "latitude": 28.7041,
                    "longitude": 77.1025
                },
                "vehicle_state": {
                    "speed_kmh": 65.5,
                    "fuel_pct": 75.0,
                    "engine_temp_celsius": 85.0,
                    "battery_voltage": 12.6,
                    "odometer_km": 45230.5,
                    "is_moving": True,
                    "engine_on": True
                }
            }
        }


class TelemetryResponse(BaseModel):
    """Response for telemetry submission"""
    status: str = Field(..., description="Status of the request")
    message: str = Field(..., description="Human-readable message")
    vehicle_id: Optional[str] = Field(None, description="Vehicle ID (UUID string) if applicable")
    timestamp: Optional[datetime] = Field(None, description="Server timestamp")

    class Config:
        json_schema_extra = {
            "example": {
                "status": "accepted",
                "message": "Telemetry data queued for processing",
                "vehicle_id": "550e8400-e29b-41d4-a716-446655440000",
                "timestamp": "2024-01-15T10:30:01+05:30"
            }
        }


class HealthResponse(BaseModel):
    """Health check response"""
    status: str = Field(..., description="Service status")
    service: str = Field(..., description="Service name")
    version: str = Field(..., description="Service version")
    timestamp: datetime = Field(..., description="Current server time")
    dependencies: dict = Field(..., description="Status of dependencies")

    class Config:
        json_schema_extra = {
            "example": {
                "status": "healthy",
                "service": "ingestion-service",
                "version": "1.0.0",
                "timestamp": "2024-01-15T10:30:00+05:30",
                "dependencies": {
                    "timescaledb": "connected",
                    "redis": "connected"
                }
            }
        }


class ErrorResponse(BaseModel):
    """Error response model"""
    status: str = Field(default="error", description="Status of the request")
    message: str = Field(..., description="Error message")
    detail: Optional[str] = Field(None, description="Detailed error information")

    class Config:
        json_schema_extra = {
            "example": {
                "status": "error",
                "message": "Invalid API key",
                "detail": "The provided API key is not authorized"
            }
        }

