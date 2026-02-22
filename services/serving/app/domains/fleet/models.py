"""
Fleet Management Domain - Models

Contains all Pydantic models for:
- Fleet management
- Vehicle management
- Fleet statistics and summaries
"""
from pydantic import BaseModel, Field, EmailStr
from datetime import datetime
from uuid import UUID
from typing import Optional, Any
from app.models.common import LocationPoint


# ============================================================================
# FLEET MODELS
# ============================================================================

class FleetResponse(BaseModel):
    """Basic fleet information"""
    fleet_id: UUID = Field(..., description="Fleet ID")
    fleet_name: str = Field(..., description="Fleet name")
    company_name: Optional[str] = Field(None, description="Company name")
    contact_email: Optional[str] = Field(None, description="Contact email")
    contact_phone: Optional[str] = Field(None, description="Contact phone")
    is_active: bool = Field(..., description="Whether fleet is active")
    created_at: datetime = Field(..., description="Creation timestamp")
    
    class Config:
        from_attributes = True


class FleetSummary(BaseModel):
    """Fleet summary with aggregated statistics"""
    fleet_id: UUID = Field(..., description="Fleet ID")
    fleet_name: str = Field(..., description="Fleet name")
    total_vehicles: int = Field(..., description="Total number of vehicles")
    active_vehicles: int = Field(..., description="Number of active vehicles")
    inactive_vehicles: int = Field(..., description="Number of inactive vehicles")
    vehicles_in_motion: int = Field(..., description="Number of vehicles currently moving")
    total_active_alerts: int = Field(..., description="Number of unresolved alerts")
    avg_fuel_level: float = Field(..., description="Average fuel level across fleet")
    total_drivers: int = Field(..., description="Total number of drivers")
    drivers_on_duty: int = Field(..., description="Number of drivers on duty")
    last_updated: datetime = Field(..., description="Last update timestamp")


class FleetStatistics(BaseModel):
    """Fleet statistics for a time period"""
    fleet_id: UUID = Field(..., description="Fleet ID")
    period_start: datetime = Field(..., description="Period start")
    period_end: datetime = Field(..., description="Period end")
    total_distance_km: float = Field(..., description="Total distance traveled by all vehicles")
    avg_speed_kmh: float = Field(..., description="Average speed across fleet")
    total_fuel_consumed_liters: Optional[float] = Field(None, description="Total fuel consumed")
    total_alerts: int = Field(..., description="Total alerts generated")
    critical_alerts: int = Field(..., description="Number of critical alerts")
    warning_alerts: int = Field(..., description="Number of warning alerts")
    total_deliveries: int = Field(..., description="Total deliveries completed")
    on_time_deliveries: int = Field(..., description="Number of on-time deliveries")


class CreateFleetRequest(BaseModel):
    """Request to create a new fleet"""
    fleet_name: str = Field(..., min_length=1, max_length=255, description="Fleet name")
    company_name: Optional[str] = Field(None, max_length=255, description="Company name")
    contact_email: Optional[EmailStr] = Field(None, description="Contact email")
    contact_phone: Optional[str] = Field(None, max_length=20, description="Contact phone")


class UpdateFleetRequest(BaseModel):
    """Request to update fleet information"""
    fleet_name: Optional[str] = Field(None, min_length=1, max_length=255, description="Fleet name")
    company_name: Optional[str] = Field(None, max_length=255, description="Company name")
    contact_email: Optional[EmailStr] = Field(None, description="Contact email")
    contact_phone: Optional[str] = Field(None, max_length=20, description="Contact phone")
    is_active: Optional[bool] = Field(None, description="Active status")


# ============================================================================
# VEHICLE MODELS
# ============================================================================

class VehicleLocation(BaseModel):
    """Vehicle location with timestamp"""
    latitude: float = Field(..., ge=-90, le=90, description="Latitude")
    longitude: float = Field(..., ge=-180, le=180, description="Longitude")
    timestamp: datetime = Field(..., description="Location timestamp")
    
    class Config:
        json_schema_extra = {
            "example": {
                "latitude": 28.7041,
                "longitude": 77.1025,
                "timestamp": "2024-01-15T10:30:00+05:30"
            }
        }


class VehicleState(BaseModel):
    """Current vehicle state from telemetry"""
    speed_kmh: float = Field(..., ge=0, description="Speed in km/h")
    fuel_pct: float = Field(..., ge=0, le=100, description="Fuel percentage")
    engine_temp_celsius: float = Field(..., description="Engine temperature in Celsius")
    battery_voltage: float = Field(..., description="Battery voltage")
    odometer_km: float = Field(..., ge=0, description="Odometer reading in km")
    is_moving: bool = Field(..., description="Whether vehicle is moving")
    engine_on: bool = Field(..., description="Whether engine is on")
    timestamp: datetime = Field(..., description="State timestamp")


class VehicleResponse(BaseModel):
    """Basic vehicle information"""
    vehicle_id: UUID = Field(..., description="Vehicle ID")
    fleet_id: UUID = Field(..., description="Fleet ID")
    registration_number: Optional[str] = Field(None, description="Registration number")
    make: Optional[str] = Field(None, description="Vehicle make")
    model: Optional[str] = Field(None, description="Vehicle model")
    year: Optional[int] = Field(None, description="Manufacturing year")
    vehicle_type: Optional[str] = Field(None, description="Vehicle type")
    status: str = Field(..., description="Vehicle status")
    is_active: bool = Field(..., description="Whether vehicle is active")
    current_location: Optional[VehicleLocation] = Field(None, description="Current location")
    current_state: Optional[VehicleState] = Field(None, description="Current state")
    
    class Config:
        from_attributes = True


class VehicleDetailResponse(VehicleResponse):
    """Detailed vehicle information with additional fields"""
    max_capacity_kg: Optional[float] = Field(None, description="Maximum capacity in kg")
    has_refrigeration: bool = Field(False, description="Has refrigeration")
    driver_id: Optional[UUID] = Field(None, description="Current driver ID")
    driver_name: Optional[str] = Field(None, description="Current driver name")
    active_alerts_count: int = Field(0, description="Number of active alerts")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")
    telemetry: Optional[Any] = Field(None, description="Latest telemetry snapshot")
    driver: Optional[Any] = Field(None, description="Current assigned driver details")


class VehicleListFilter(BaseModel):
    """Filters for vehicle list queries"""
    fleet_id: Optional[UUID] = Field(None, description="Filter by fleet")
    status: Optional[str] = Field(None, description="Filter by status")
    vehicle_type: Optional[str] = Field(None, description="Filter by type")
    is_active: Optional[bool] = Field(None, description="Filter by active status")
    search: Optional[str] = Field(None, description="Search in registration, make, model")


class VehicleStatistics(BaseModel):
    """Vehicle statistics"""
    vehicle_id: UUID = Field(..., description="Vehicle ID")
    total_distance_km: float = Field(..., description="Total distance traveled")
    avg_speed_kmh: float = Field(..., description="Average speed")
    avg_fuel_pct: float = Field(..., description="Average fuel level")
    total_alerts: int = Field(..., description="Total alerts generated")
    uptime_hours: float = Field(..., description="Total uptime in hours")
    period_start: datetime = Field(..., description="Statistics period start")
    period_end: datetime = Field(..., description="Statistics period end")
