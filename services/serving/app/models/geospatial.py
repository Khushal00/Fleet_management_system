"""
Geospatial Models - Pydantic schemas for API
"""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from uuid import UUID


class LocationPoint(BaseModel):
    """Geographic location point"""
    latitude: float = Field(..., ge=-90, le=90, description="Latitude")
    longitude: float = Field(..., ge=-180, le=180, description="Longitude")


class NearbyVehicleResult(BaseModel):
    """Nearby vehicle search result"""
    vehicle_id: UUID = Field(..., description="Vehicle ID")
    distance_km: float = Field(..., description="Distance from search point in km")
    current_latitude: float = Field(..., description="Current latitude")
    current_longitude: float = Field(..., description="Current longitude")
    current_speed: float = Field(..., description="Current speed in km/h")
    status: str = Field(..., description="Vehicle status")
    eta_minutes: int = Field(..., description="Estimated time to reach search point")


class GeofenceCheckRequest(BaseModel):
    """Geofence check request"""
    latitude: float = Field(..., ge=-90, le=90, description="Location latitude")
    longitude: float = Field(..., ge=-180, le=180, description="Location longitude")
    geofence_id: UUID = Field(..., description="Geofence ID to check")


class GeofenceCheckResponse(BaseModel):
    """Geofence check response"""
    inside_geofence: bool = Field(..., description="Whether location is inside geofence")
    distance_from_boundary_km: Optional[float] = Field(None, description="Distance from geofence boundary")
    geofence_name: str = Field(..., description="Geofence name")
    closest_point_latitude: Optional[float] = None
    closest_point_longitude: Optional[float] = None


class RouteSegment(BaseModel):
    """Route segment"""
    latitude: float = Field(..., description="Latitude")
    longitude: float = Field(..., description="Longitude")
    timestamp: datetime = Field(..., description="Timestamp")


class RouteResponse(BaseModel):
    """Vehicle route response"""
    vehicle_id: UUID = Field(..., description="Vehicle ID")
    start_time: datetime = Field(..., description="Route start time")
    end_time: datetime = Field(..., description="Route end time")
    total_distance_km: float = Field(..., description="Total distance traveled")
    segments: List[RouteSegment] = Field(..., description="Route segments/waypoints")
    polyline: Optional[str] = Field(None, description="Encoded polyline")
