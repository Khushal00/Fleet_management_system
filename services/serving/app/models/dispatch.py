"""
Dispatch Models - Pydantic schemas for API
"""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from uuid import UUID


class VehicleMatchResult(BaseModel):
    """Vehicle match result for dispatch"""
    vehicle_id: UUID = Field(..., description="Vehicle ID")
    distance_from_pickup: float = Field(..., description="Distance from pickup location in km")
    eta: int = Field(..., description="Estimated time of arrival in minutes")
    availability_score: float = Field(..., ge=0, le=100, description="Availability score 0-100")


class FindAvailableVehiclesRequest(BaseModel):
    """Find available vehicles request"""
    pickup_latitude: float = Field(..., description="Pickup location latitude")
    pickup_longitude: float = Field(..., description="Pickup location longitude")
    radius_km: float = Field(default=50, ge=1, description="Search radius in km")
    vehicle_type: Optional[str] = Field(None, description="Preferred vehicle type")


class AssignVehicleRequest(BaseModel):
    """Assign vehicle request"""
    vehicle_id: UUID = Field(..., description="Vehicle to assign")
    delivery_id: str = Field(..., description="Delivery/job ID")
    pickup_latitude: float = Field(..., description="Pickup location latitude")
    pickup_longitude: float = Field(..., description="Pickup location longitude")
    delivery_latitude: float = Field(..., description="Delivery location latitude")
    delivery_longitude: float = Field(..., description="Delivery location longitude")
    priority: str = Field(default="NORMAL", description="Assignment priority")


class AssignmentResponse(BaseModel):
    """Assignment response"""
    id: UUID = Field(..., description="Assignment ID")
    vehicle_id: UUID = Field(..., description="Vehicle ID")
    delivery_id: str = Field(..., description="Delivery ID")
    status: str = Field(..., description="Assignment status")
    assigned_at: datetime = Field(..., description="Assignment time")
    estimated_pickup_time: datetime = Field(..., description="Estimated pickup time")
    estimated_delivery_time: Optional[datetime] = None


class AssignmentListResponse(BaseModel):
    """Assignment list response"""
    items: List[AssignmentResponse] = Field(..., description="List of assignments")
    total: int = Field(..., description="Total assignments")
    active_count: int = Field(..., description="Active assignments")
