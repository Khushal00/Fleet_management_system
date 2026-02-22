"""
Fleet Models - Pydantic schemas for API
"""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from uuid import UUID


class FleetStatistics(BaseModel):
    """Fleet statistics"""
    total_vehicles: int = Field(default=0)
    active_vehicles: int = Field(default=0)
    total_distance: float = Field(default=0)
    average_speed: float = Field(default=0)
    fuel_consumed: float = Field(default=0)
    maintenance_issues: int = Field(default=0)


class FleetSummary(BaseModel):
    """Fleet summary response"""
    fleet_id: UUID = Field(..., description="Fleet ID")
    name: str = Field(..., description="Fleet name")
    total_vehicles: int = Field(..., description="Total vehicles in fleet")
    available_vehicles: int = Field(..., description="Available vehicles")
    in_transit_vehicles: int = Field(..., description="Vehicles in transit")
    maintenance_vehicles: int = Field(..., description="Vehicles under maintenance")


class FleetResponse(BaseModel):
    """Fleet profile response"""
    id: UUID = Field(..., description="Fleet ID")
    name: str = Field(..., description="Fleet name")
    description: Optional[str] = None
    organization_id: UUID = Field(..., description="Organization ID")
    manager_id: UUID = Field(..., description="Fleet manager ID")
    active_vehicles: int = Field(default=0, description="Number of active vehicles")
    total_vehicles: int = Field(default=0, description="Total vehicles")
    statistics: Optional[FleetStatistics] = None
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")

    class Config:
        from_attributes = True


class FleetListResponse(BaseModel):
    """Fleet list response with pagination"""
    items: List[FleetResponse] = Field(..., description="List of fleets")
    total: int = Field(..., description="Total number of fleets")
    page: int = Field(..., description="Current page")
    limit: int = Field(..., description="Items per page")
