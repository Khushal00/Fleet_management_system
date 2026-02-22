"""
Alert Models - Pydantic schemas for API
"""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from uuid import UUID


class AlertResponse(BaseModel):
    """Alert response"""
    id: UUID = Field(..., description="Alert ID")
    vehicle_id: UUID = Field(..., description="Vehicle ID")
    fleet_id: UUID = Field(..., description="Fleet ID")
    alert_type: str = Field(..., description="Alert type (SPEEDING, HARSH_BRAKE, HARSH_ACCELERATION, ENGINE_ISSUE, etc)")
    severity: str = Field(..., description="Severity level (LOW, MEDIUM, HIGH, CRITICAL)")
    message: str = Field(..., description="Alert message")
    location_latitude: Optional[float] = None
    location_longitude: Optional[float] = None
    status: str = Field(default="OPEN", description="Alert status (OPEN, ACKNOWLEDGED, RESOLVED)")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")
    acknowledged_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class AlertListResponse(BaseModel):
    """Alert list response with pagination"""
    items: List[AlertResponse] = Field(..., description="List of alerts")
    total: int = Field(..., description="Total number of alerts")
    page: int = Field(..., description="Current page")
    limit: int = Field(..., description="Items per page")


class AlertStatistics(BaseModel):
    """Alert statistics"""
    total_alerts: int = Field(..., description="Total alerts")
    open_alerts: int = Field(..., description="Open alerts")
    acknowledged_alerts: int = Field(..., description="Acknowledged alerts")
    resolved_alerts: int = Field(..., description="Resolved alerts")
    critical_alerts: int = Field(..., description="Critical alerts")
    high_alerts: int = Field(..., description="High severity alerts")


class AcknowledgeAlertRequest(BaseModel):
    """Acknowledge alert request"""
    notes: Optional[str] = Field(None, description="Acknowledgment notes")
