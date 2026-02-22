"""
Dispatch Domain - Models

Contains all Pydantic models for:
- Driver management
- Vehicle-driver assignments
- Dispatch operations (vehicle matching, assignment)
"""
from pydantic import BaseModel, Field, EmailStr
from datetime import datetime
from uuid import UUID
from typing import Optional, Dict, List
from app.models.common import LocationPoint


# ============================================================================
# DRIVER MODELS
# ============================================================================

class DriverResponse(BaseModel):
    """Driver information"""
    driver_id: UUID = Field(..., description="Driver ID")
    name: str = Field(..., description="Driver name")
    phone: Optional[str] = Field(None, description="Phone number")
    email: Optional[str] = Field(None, description="Email address")
    fleet_id: UUID = Field(..., description="Fleet ID")
    current_vehicle_id: Optional[UUID] = Field(None, description="Currently assigned vehicle ID")
    status: str = Field(..., description="Driver status: on_duty, off_duty, on_break")
    rating: float = Field(..., ge=0, le=5, description="Driver rating (0-5)")
    total_deliveries: int = Field(..., ge=0, description="Total deliveries completed")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")
    
    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "driver_id": "550e8400-e29b-41d4-a716-446655440000",
                "name": "Rajesh Kumar",
                "phone": "+91-9876543210",
                "email": "rajesh@fleet.com",
                "fleet_id": "660e8400-e29b-41d4-a716-446655440000",
                "current_vehicle_id": "770e8400-e29b-41d4-a716-446655440000",
                "status": "on_duty",
                "rating": 4.5,
                "total_deliveries": 245,
                "created_at": "2024-01-01T00:00:00+05:30",
                "updated_at": "2024-01-15T10:30:00+05:30"
            }
        }


class CreateDriverRequest(BaseModel):
    """Request to create a new driver"""
    name: str = Field(..., min_length=1, max_length=255, description="Driver name")
    phone: Optional[str] = Field(None, max_length=20, description="Phone number")
    email: Optional[EmailStr] = Field(None, description="Email address")
    fleet_id: UUID = Field(..., description="Fleet ID")


class UpdateDriverRequest(BaseModel):
    """Request to update driver information"""
    name: Optional[str] = Field(None, min_length=1, max_length=255, description="Driver name")
    phone: Optional[str] = Field(None, max_length=20, description="Phone number")
    email: Optional[EmailStr] = Field(None, description="Email address")
    current_vehicle_id: Optional[UUID] = Field(None, description="Assigned vehicle ID")
    status: Optional[str] = Field(None, description="Driver status")


class DriverStatistics(BaseModel):
    """Driver performance statistics"""
    driver_id: UUID = Field(..., description="Driver ID")
    period_start: datetime = Field(..., description="Period start")
    period_end: datetime = Field(..., description="Period end")
    total_deliveries: int = Field(..., description="Total deliveries in period")
    on_time_deliveries: int = Field(..., description="On-time deliveries")
    late_deliveries: int = Field(..., description="Late deliveries")
    total_distance_km: float = Field(..., description="Total distance driven")
    avg_speed_kmh: float = Field(..., description="Average speed")
    total_alerts: int = Field(..., description="Total alerts generated")
    rating: float = Field(..., description="Current rating")
    hours_on_duty: float = Field(..., description="Total hours on duty")


# ============================================================================
# ASSIGNMENT MODELS
# ============================================================================

class AssignmentResponse(BaseModel):
    """Vehicle assignment information"""
    assignment_id: UUID = Field(..., description="Assignment ID")
    vehicle_id: UUID = Field(..., description="Vehicle ID")
    driver_id: UUID = Field(..., description="Driver ID")
    fleet_id: Optional[UUID] = Field(None, description="Fleet ID (from vehicle/driver)")
    status: str = Field(..., description="Assignment status")
    assigned_at: datetime = Field(..., description="Assignment start time")
    started_at: Optional[datetime] = Field(None, description="When driver started the assignment")
    completed_at: Optional[datetime] = Field(None, description="Assignment completion time")
    
    class Config:
        from_attributes = True


class UpdateAssignmentStatusRequest(BaseModel):
    """Request to update assignment status"""
    status: str = Field(..., description="New status: pending, in_progress, completed, cancelled")


# ============================================================================
# DISPATCH MODELS (Vehicle Matching & Assignment)
# ============================================================================

class FindVehiclesRequest(BaseModel):
    """Request to find available vehicles for dispatch"""
    delivery_location: LocationPoint = Field(..., description="Delivery destination")
    required_capacity_kg: float = Field(..., gt=0, description="Required cargo capacity in kg")
    urgency: str = Field(..., description="Urgency level: normal, urgent, critical")
    item_type: Optional[str] = Field(None, description="Item type (e.g., perishable, fragile)")
    radius_km: float = Field(10, ge=1, le=50, description="Search radius in km")
    fleet_id: Optional[UUID] = Field(None, description="Limit search to specific fleet")
    
    class Config:
        json_schema_extra = {
            "example": {
                "delivery_location": {
                    "latitude": 28.6315,
                    "longitude": 77.2167
                },
                "required_capacity_kg": 500,
                "urgency": "urgent",
                "item_type": "perishable",
                "radius_km": 10,
                "fleet_id": "550e8400-e29b-41d4-a716-446655440000"
            }
        }


class VehicleMatch(BaseModel):
    """Matched vehicle for dispatch"""
    vehicle_id: UUID = Field(..., description="Vehicle ID")
    registration_number: str = Field(..., description="Registration number")
    vehicle_type: str = Field(..., description="Vehicle type")
    distance_km: float = Field(..., description="Distance from delivery location")
    match_score: float = Field(..., ge=0, le=100, description="Match score (0-100)")
    driver_id: Optional[UUID] = Field(None, description="Driver ID")
    driver_name: Optional[str] = Field(None, description="Driver name")
    driver_rating: Optional[float] = Field(None, description="Driver rating")
    current_fuel_pct: float = Field(..., description="Current fuel level")
    available_capacity_kg: float = Field(..., description="Available cargo capacity")
    eta_minutes: int = Field(..., description="Estimated time of arrival in minutes")
    current_location: LocationPoint = Field(..., description="Current vehicle location")

    class Config:
        json_schema_extra = {
            "example": {
                "vehicle_id": "770e8400-e29b-41d4-a716-446655440000",
                "registration_number": "DL01AB1234",
                "vehicle_type": "refrigerated_truck",
                "distance_km": 3.5,
                "match_score": 85.5,
                "driver_id": "880e8400-e29b-41d4-a716-446655440000",
                "driver_name": "Rajesh Kumar",
                "driver_rating": 4.5,
                "current_fuel_pct": 75.0,
                "available_capacity_kg": 800,
                "eta_minutes": 15,
                "current_location": {
                    "latitude": 28.7041,
                    "longitude": 77.1025
                }
            }
        }


class AssignVehicleRequest(BaseModel):
    """Request to assign a vehicle to a delivery"""
    vehicle_id: UUID = Field(..., description="Vehicle ID")
    driver_id: UUID = Field(..., description="Driver ID")
    pickup_location: LocationPoint = Field(..., description="Pickup location")
    delivery_location: LocationPoint = Field(..., description="Delivery location")
    item_type: str = Field(..., description="Item type")
    item_weight_kg: float = Field(..., gt=0, description="Item weight in kg")

    class Config:
        json_schema_extra = {
            "example": {
                "vehicle_id": "770e8400-e29b-41d4-a716-446655440000",
                "driver_id": "880e8400-e29b-41d4-a716-446655440000",
                "pickup_location": {
                    "latitude": 28.7041,
                    "longitude": 77.1025
                },
                "delivery_location": {
                    "latitude": 28.6315,
                    "longitude": 77.2167
                },
                "item_type": "perishable",
                "item_weight_kg": 500
            }
        }

