"""
Vehicle Models - Pydantic schemas for API
"""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from uuid import UUID


class VehicleLocation(BaseModel):
    """Vehicle location data"""
    latitude: float = Field(..., description="Latitude coordinate")
    longitude: float = Field(..., description="Longitude coordinate")
    heading: Optional[float] = Field(None, description="Vehicle heading in degrees")
    speed: Optional[float] = Field(None, description="Vehicle speed in km/h")
    timestamp: datetime = Field(..., description="Location timestamp")


class VehicleTelemetry(BaseModel):
    """Vehicle telemetry data"""
    fuel_level: Optional[float] = Field(None, description="Fuel level percentage")
    engine_temperature: Optional[float] = Field(None, description="Engine temperature in Celsius")
    battery_voltage: Optional[float] = Field(None, description="Battery voltage")
    tire_pressure: Optional[dict] = Field(None, description="Tire pressure readings")
    mileage: Optional[float] = Field(None, description="Vehicle mileage in km")
    timestamp: datetime = Field(..., description="Telemetry timestamp")


class VehicleStatistics(BaseModel):
    """Vehicle statistics"""
    total_distance: float = Field(default=0, description="Total distance traveled")
    average_speed: float = Field(default=0, description="Average speed")
    max_speed: float = Field(default=0, description="Maximum speed")
    fuel_consumed: float = Field(default=0, description="Fuel consumed")
    engine_hours: float = Field(default=0, description="Total engine hours")
    idle_time: float = Field(default=0, description="Total idle time in hours")


class VehicleResponse(BaseModel):
    """Vehicle profile response"""
    id: UUID = Field(..., description="Vehicle ID")
    fleet_id: UUID = Field(..., description="Fleet ID")
    registration_number: str = Field(..., description="Vehicle registration number")
    vin: str = Field(..., description="Vehicle VIN")
    make: str = Field(..., description="Vehicle make")
    model: str = Field(..., description="Vehicle model")
    year: int = Field(..., description="Vehicle year")
    vehicle_type: str = Field(..., description="Vehicle type (TRUCK, VAN, CAR, MOTORCYCLE)")
    status: str = Field(default="AVAILABLE", description="Vehicle status (AVAILABLE, IN_TRANSIT, MAINTENANCE)")
    current_location: Optional[VehicleLocation] = None
    latest_telemetry: Optional[VehicleTelemetry] = None
    statistics: Optional[VehicleStatistics] = None
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")

    class Config:
        from_attributes = True


class VehicleListResponse(BaseModel):
    """Vehicle list response with pagination"""
    items: List[VehicleResponse] = Field(..., description="List of vehicles")
    total: int = Field(..., description="Total number of vehicles")
    page: int = Field(..., description="Current page")
    limit: int = Field(..., description="Items per page")


class LocationHistoryResponse(BaseModel):
    """Location history response"""
    vehicle_id: UUID = Field(..., description="Vehicle ID")
    locations: List[VehicleLocation] = Field(..., description="List of locations")
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None


class VehicleRouteResponse(BaseModel):
    """Vehicle route response"""
    vehicle_id: UUID = Field(..., description="Vehicle ID")
    start_location: VehicleLocation = Field(..., description="Start location")
    end_location: VehicleLocation = Field(..., description="End location")
    distance: float = Field(..., description="Route distance in km")
    duration: float = Field(..., description="Route duration in minutes")
    waypoints: List[VehicleLocation] = Field(default_factory=list, description="Route waypoints")
