"""
Alert Service - Alert Evaluation & Deduplication

Responsibility:
- Evaluate alert rules against telemetry
- Check deduplication in Redis
- Create alerts in database
- Set deduplication keys
"""
import json
import time
from typing import Dict, Any
from datetime import datetime
from app.db.timescale import db
from app.db.redis import cache
from app.schemas.alert import (
    Alert,
    AlertEvaluationResult,
    ALERT_RULES
)


class DateTimeEncoder(json.JSONEncoder):
    """Custom JSON encoder that handles datetime objects"""
    def default(self, obj):
        if isinstance(obj, datetime):
            return obj.isoformat()
        return super().default(obj)


class AlertService:
    """Service for evaluating and managing alerts"""
    
    async def evaluate_alerts(self, payload: Dict[str, Any]) -> AlertEvaluationResult:
        """
        Evaluate all alert rules against telemetry data
        
        Args:
            payload: Telemetry data dictionary
            
        Returns:
            AlertEvaluationResult with triggered alerts and deduplication count
        """
        start_time = time.time()
        
        vehicle_id = payload['vehicle_id']
        fleet_id = payload['fleet_id']
        vehicle_state = payload['vehicle_state']
        timestamp = payload['timestamp']
        
        alerts_triggered = []
        deduplicated_count = 0
        
        # Evaluate each alert rule
        for rule in ALERT_RULES:
            # Get the field value from vehicle state
            field_value = vehicle_state.get(rule.field_name)
            
            if field_value is None:
                continue  # Skip if field not present
            
            # Check if alert should trigger
            if rule.evaluate(field_value):
                # Check deduplication
                is_duplicate = await self.check_deduplication(vehicle_id, rule.alert_type.value)
                
                if not is_duplicate:
                    # Create alert
                    alert = Alert(
                        timestamp=timestamp if isinstance(timestamp, datetime) else datetime.fromisoformat(str(timestamp)),
                        vehicle_id=vehicle_id,
                        fleet_id=fleet_id,
                        alert_type=rule.alert_type,
                        severity=rule.severity,
                        message=rule.format_message(field_value, vehicle_id),
                        trigger_value=field_value,
                        threshold_value=rule.threshold
                    )
                    
                    # Save to database and set dedup key
                    await self.create_alert(alert, rule.dedup_ttl_seconds)
                    alerts_triggered.append(alert)
                else:
                    deduplicated_count += 1
        
        elapsed_ms = (time.time() - start_time) * 1000
        
        return AlertEvaluationResult(
            alerts_triggered=alerts_triggered,
            alerts_deduplicated=deduplicated_count,
            evaluation_time_ms=elapsed_ms
        )
    
    async def check_deduplication(self, vehicle_id: str, alert_type: str) -> bool:
        """
        Check if alert was recently triggered (deduplication)
        
        Args:
            vehicle_id: Vehicle identifier
            alert_type: Type of alert
            
        Returns:
            True if alert exists (should be deduplicated), False otherwise
        """
        try:
            return await cache.check_alert_dedup(vehicle_id, alert_type)
        except Exception as e:
            print(f"⚠️ Error checking alert deduplication: {e}")
            return False  # If Redis fails, allow alert to trigger
    
    async def create_alert(self, alert: Alert, dedup_ttl: int) -> int:
        """
        Create alert in database and set deduplication key
        
        Args:
            alert: Alert domain object
            dedup_ttl: Deduplication TTL in seconds
            
        Returns:
            Alert ID from database
        """
        # Insert into database
        query = """
            INSERT INTO vehicle_alerts (
                timestamp, vehicle_id, fleet_id,
                alert_type, severity, message,
                metadata, resolved, resolved_at
            ) VALUES (
                $1, $2, $3,
                $4, $5, $6,
                $7, $8, $9
            )
            RETURNING id
        """
        
        try:
            alert_id = await db.fetchval(
                query,
                alert.timestamp,
                alert.vehicle_id,
                alert.fleet_id,
                alert.alert_type.value,
                alert.severity.value,
                alert.message,
                json.dumps(alert.to_dict()['metadata'], cls=DateTimeEncoder),  # JSONB metadata
                alert.resolved,
                alert.resolved_at
            )
            
            # Set deduplication key in Redis
            await cache.set_alert_dedup(
                alert.vehicle_id,
                alert.alert_type.value,
                ttl=dedup_ttl
            )
            
            return alert_id
            
        except Exception as e:
            print(f"❌ Error creating alert: {e}")
            raise

