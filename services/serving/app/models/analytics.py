"""
Analytics-related Pydantic models
"""
from pydantic import BaseModel, Field
from datetime import datetime
from uuid import UUID
from typing import List, Optional, Dict


class FleetOverview(BaseModel):
    """Fleet overview analytics"""
    fleet_id: UUID = Field(..., description="Fleet ID")
    period_start: datetime = Field(..., description="Period start")
    period_end: datetime = Field(..., description="Period end")
    total_vehicles: int = Field(..., description="Total vehicles")
    active_vehicles: int = Field(..., description="Active vehicles")
    total_distance_km: float = Field(..., description="Total distance traveled")
    avg_speed_kmh: float = Field(..., description="Average speed")
    total_fuel_consumed_liters: Optional[float] = Field(None, description="Total fuel consumed")
    total_alerts: int = Field(..., description="Total alerts")
    critical_alerts: int = Field(..., description="Critical alerts")
    total_deliveries: int = Field(..., description="Total deliveries")
    on_time_deliveries: int = Field(..., description="On-time deliveries")


class FuelAnalytics(BaseModel):
    """Fuel consumption analytics"""
    fleet_id: Optional[UUID] = Field(None, description="Fleet ID")
    vehicle_id: Optional[UUID] = Field(None, description="Vehicle ID")
    period_start: datetime = Field(..., description="Period start")
    period_end: datetime = Field(..., description="Period end")
    avg_fuel_level_pct: float = Field(..., description="Average fuel level")
    min_fuel_level_pct: float = Field(..., description="Minimum fuel level")
    max_fuel_level_pct: float = Field(..., description="Maximum fuel level")
    estimated_consumption_liters: Optional[float] = Field(None, description="Estimated consumption")
    fuel_efficiency_km_per_liter: Optional[float] = Field(None, description="Fuel efficiency")
    low_fuel_incidents: int = Field(..., description="Number of low fuel incidents")


class DriverAnalytics(BaseModel):
    """Driver performance analytics"""
    fleet_id: UUID = Field(..., description="Fleet ID")
    period_start: datetime = Field(..., description="Period start")
    period_end: datetime = Field(..., description="Period end")
    total_drivers: int = Field(..., description="Total drivers")
    active_drivers: int = Field(..., description="Active drivers")
    avg_rating: float = Field(..., description="Average driver rating")
    total_deliveries: int = Field(..., description="Total deliveries")
    on_time_delivery_rate: float = Field(..., description="On-time delivery rate (0-1)")
    top_performers: List[Dict] = Field(..., description="Top performing drivers")


class HeatmapPoint(BaseModel):
    """Location heatmap data point"""
    latitude: float = Field(..., description="Latitude")
    longitude: float = Field(..., description="Longitude")
    intensity: int = Field(..., description="Number of data points at this location")


class LocationHeatmap(BaseModel):
    """Location heatmap for fleet activity"""
    fleet_id: UUID = Field(..., description="Fleet ID")
    period_start: datetime = Field(..., description="Period start")
    period_end: datetime = Field(..., description="Period end")
    points: List[HeatmapPoint] = Field(..., description="Heatmap points")
    total_points: int = Field(..., description="Total data points")


class TrendData(BaseModel):
    """Time-series trend data"""
    timestamp: datetime = Field(..., description="Timestamp")
    value: float = Field(..., description="Metric value")


class MetricTrend(BaseModel):
    """Metric trend over time"""
    metric_name: str = Field(..., description="Metric name")
    period_start: datetime = Field(..., description="Period start")
    period_end: datetime = Field(..., description="Period end")
    data_points: List[TrendData] = Field(..., description="Trend data points")
    avg_value: float = Field(..., description="Average value")
    min_value: float = Field(..., description="Minimum value")
    max_value: float = Field(..., description="Maximum value")

