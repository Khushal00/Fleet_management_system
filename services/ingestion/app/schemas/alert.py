"""
Alert domain models and business rules

This module contains:
- Alert type and severity enumerations
- Alert rule configurations
- Alert domain models
- Business logic for alert evaluation
"""
from enum import Enum
from typing import Optional, Literal
from pydantic import BaseModel, Field
from datetime import datetime
from uuid import UUID


class AlertType(str, Enum):
    """Alert types supported by the system"""
    SPEEDING = "speeding"
    LOW_FUEL = "low_fuel"
    ENGINE_OVERHEAT = "engine_overheat"


class AlertSeverity(str, Enum):
    """Alert severity levels"""
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class AlertRule(BaseModel):
    """
    Alert rule configuration
    
    Defines how to evaluate a specific alert type
    """
    alert_type: AlertType
    severity: AlertSeverity
    field_name: str = Field(..., description="Field to check in vehicle_state")
    threshold: float = Field(..., description="Threshold value for comparison")
    resolve_threshold: float = Field(..., description="Recovery threshold value for resolving active incidents")
    comparison: Literal["gt", "lt", "eq"] = Field(..., description="Comparison operator: gt (>), lt (<), eq (==)")
    dedup_ttl_seconds: int = Field(default=300, description="Deduplication TTL in seconds (default: 5 minutes)")
    message_template: str = Field(..., description="Alert message template")
    
    class Config:
        frozen = True  # Immutable
    
    def evaluate(self, value: float) -> bool:
        """
        Evaluate if the alert should trigger
        
        Args:
            value: Current value from telemetry
            
        Returns:
            True if alert should trigger, False otherwise
        """
        if self.comparison == "gt":
            return value > self.threshold
        elif self.comparison == "lt":
            return value < self.threshold
        else:  # eq
            return value == self.threshold

    def is_resolved(self, value: float) -> bool:
        """
        Evaluate if an active incident should auto-resolve.
        Uses hysteresis with resolve_threshold.
        """
        if self.comparison == "gt":
            return value < self.resolve_threshold
        elif self.comparison == "lt":
            return value > self.resolve_threshold
        else:
            return value == self.resolve_threshold
    
    def format_message(self, trigger_value: float, vehicle_id: str) -> str:
        """
        Format alert message with actual values
        
        Args:
            trigger_value: The value that triggered the alert
            vehicle_id: Vehicle identifier
            
        Returns:
            Formatted alert message
        """
        return self.message_template.format(
            vehicle_id=vehicle_id,
            trigger_value=trigger_value,
            threshold=self.threshold
        )


# Alert rule configurations
ALERT_RULES = [
    AlertRule(
        alert_type=AlertType.SPEEDING,
        severity=AlertSeverity.WARNING,
        field_name="speed_kmh",
        threshold=100.0,
        resolve_threshold=95.0,
        comparison="gt",
        dedup_ttl_seconds=300,  # 5 minutes
        message_template="Vehicle {vehicle_id} is speeding: {trigger_value} km/h (limit: {threshold} km/h)"
    ),
    AlertRule(
        alert_type=AlertType.LOW_FUEL,
        severity=AlertSeverity.CRITICAL,
        field_name="fuel_pct",
        threshold=10.0,
        resolve_threshold=12.0,
        comparison="lt",
        dedup_ttl_seconds=600,  # 10 minutes
        message_template="Vehicle {vehicle_id} has low fuel: {trigger_value}% (threshold: {threshold}%)"
    ),
    AlertRule(
        alert_type=AlertType.ENGINE_OVERHEAT,
        severity=AlertSeverity.CRITICAL,
        field_name="engine_temp_celsius",
        threshold=100.0,
        resolve_threshold=95.0,
        comparison="gt",
        dedup_ttl_seconds=300,  # 5 minutes
        message_template="Vehicle {vehicle_id} engine overheating: {trigger_value}°C (threshold: {threshold}°C)"
    ),
]


class Alert(BaseModel):
    """
    Alert domain model
    
    Represents an alert in the system with business logic
    """
    id: Optional[int] = None
    timestamp: datetime
    vehicle_id: str
    fleet_id: str
    alert_type: AlertType
    severity: AlertSeverity
    message: str
    trigger_value: float
    threshold_value: float
    event_action: Literal["opened", "updated", "resolved"] = "opened"
    resolved: bool = False
    resolved_at: Optional[datetime] = None
    
    def is_active(self) -> bool:
        """Check if alert is still active"""
        return not self.resolved and self.resolved_at is None
    
    def resolve(self) -> None:
        """Mark alert as resolved"""
        if self.resolved:
            raise ValueError("Alert already resolved")
        self.resolved = True
        self.resolved_at = datetime.utcnow()
    
    def to_dict(self) -> dict:
        """Convert to dictionary for database insertion"""
        return {
            "timestamp": self.timestamp,
            "vehicle_id": self.vehicle_id,
            "fleet_id": self.fleet_id,
            "alert_type": self.alert_type.value,
            "severity": self.severity.value,
            "message": self.message,
            "metadata": {
                "trigger_value": self.trigger_value,
                "threshold_value": self.threshold_value
            },
            "resolved": self.resolved,
            "resolved_at": self.resolved_at,
            "event_action": self.event_action,
        }


class AlertEvaluationResult(BaseModel):
    """Result of evaluating alerts for one telemetry message"""
    alerts_triggered: list[Alert] = Field(default_factory=list)
    alerts_opened: int = 0
    alerts_resolved: int = 0
    alerts_deduplicated: int = 0
    evaluation_time_ms: float = 0.0
