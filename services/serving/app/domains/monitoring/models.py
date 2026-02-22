"""
Monitoring Domain - Models

Contains all Pydantic models for:
- Alert information
- Alert acknowledgment
- Alert filtering
- Alert statistics
"""
from pydantic import BaseModel, Field
from datetime import datetime
from uuid import UUID
from typing import Optional


class AlertResponse(BaseModel):
    """Alert information"""
    id: int = Field(..., description="Alert ID")
    timestamp: datetime = Field(..., description="Alert timestamp")
    vehicle_id: str = Field(..., description="Vehicle ID (VARCHAR from ingestion)")
    fleet_id: str = Field(..., description="Fleet ID (VARCHAR from ingestion)")
    alert_type: str = Field(..., description="Alert type")
    severity: str = Field(..., description="Alert severity: critical, warning, info")
    message: Optional[str] = Field(None, description="Alert message")
    metadata: Optional[dict] = Field(None, description="Additional metadata")
    resolved: bool = Field(..., description="Whether alert is resolved")
    resolved_at: Optional[datetime] = Field(None, description="Resolution timestamp")
    created_at: datetime = Field(..., description="Creation timestamp")
    
    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "id": 12345,
                "timestamp": "2024-01-15T10:30:00+05:30",
                "vehicle_id": "VH-0001",
                "fleet_id": "fleet_delhi_jaipur",
                "alert_type": "engine_overheat",
                "severity": "critical",
                "message": "Engine temperature exceeded 100°C",
                "metadata": {"temp": 105.5, "threshold": 100},
                "resolved": False,
                "resolved_at": None,
                "created_at": "2024-01-15T10:30:01+05:30"
            }
        }


class AcknowledgeAlertRequest(BaseModel):
    """Request to acknowledge an alert"""
    notes: Optional[str] = Field(None, max_length=500, description="Acknowledgment notes")
    
    class Config:
        json_schema_extra = {
            "example": {
                "notes": "Maintenance scheduled for tomorrow"
            }
        }


class AlertListFilter(BaseModel):
    """Filters for alert list queries"""
    fleet_id: Optional[str] = Field(None, description="Filter by fleet")
    vehicle_id: Optional[str] = Field(None, description="Filter by vehicle")
    alert_type: Optional[str] = Field(None, description="Filter by alert type")
    severity: Optional[str] = Field(None, description="Filter by severity")
    resolved: Optional[bool] = Field(None, description="Filter by resolution status")
    start_date: Optional[datetime] = Field(None, description="Start date")
    end_date: Optional[datetime] = Field(None, description="End date")


class AlertStatistics(BaseModel):
    """Alert statistics for a fleet or vehicle"""
    total_alerts: int = Field(..., description="Total number of alerts")
    critical_alerts: int = Field(..., description="Number of critical alerts")
    warning_alerts: int = Field(..., description="Number of warning alerts")
    info_alerts: int = Field(..., description="Number of info alerts")
    resolved_alerts: int = Field(..., description="Number of resolved alerts")
    unresolved_alerts: int = Field(..., description="Number of unresolved alerts")
    avg_resolution_time_minutes: Optional[float] = Field(None, description="Average resolution time")
    most_common_alert_type: Optional[str] = Field(None, description="Most common alert type")
    period_start: datetime = Field(..., description="Statistics period start")
    period_end: datetime = Field(..., description="Statistics period end")

