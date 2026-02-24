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

    @staticmethod
    def _coerce_metadata(metadata: Any) -> Dict[str, Any]:
        if metadata is None:
            return {}
        if isinstance(metadata, dict):
            return metadata
        if isinstance(metadata, str):
            try:
                decoded = json.loads(metadata)
                return decoded if isinstance(decoded, dict) else {}
            except Exception:
                return {}
        return {}
    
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
        alerts_opened = 0
        alerts_resolved = 0
        deduplicated_count = 0
        
        # Evaluate each alert rule
        for rule in ALERT_RULES:
            # Get the field value from vehicle state
            field_value = vehicle_state.get(rule.field_name)
            
            if field_value is None:
                continue  # Skip if field not present
            
            event_ts = timestamp if isinstance(timestamp, datetime) else datetime.fromisoformat(str(timestamp))
            active_alert = await self.get_active_alert(vehicle_id, fleet_id, rule.alert_type.value)
            is_breached = rule.evaluate(field_value)

            if is_breached:
                if active_alert:
                    await self.update_active_alert(active_alert, event_ts, field_value, rule, vehicle_id)
                    deduplicated_count += 1
                else:
                    alert = Alert(
                        timestamp=event_ts,
                        vehicle_id=vehicle_id,
                        fleet_id=fleet_id,
                        alert_type=rule.alert_type,
                        severity=rule.severity,
                        message=rule.format_message(field_value, vehicle_id),
                        trigger_value=field_value,
                        threshold_value=rule.threshold,
                        event_action="opened",
                        resolved=False,
                    )
                    await self.create_alert(alert, rule.dedup_ttl_seconds)
                    alerts_triggered.append(alert)
                    alerts_opened += 1
            else:
                if active_alert and rule.is_resolved(field_value):
                    resolved_alert = await self.resolve_active_alert(
                        active_alert=active_alert,
                        resolved_at=event_ts,
                        resolved_value=field_value,
                        rule=rule,
                        vehicle_id=vehicle_id,
                        fleet_id=fleet_id,
                    )
                    alerts_triggered.append(resolved_alert)
                    alerts_resolved += 1
        
        elapsed_ms = (time.time() - start_time) * 1000
        
        return AlertEvaluationResult(
            alerts_triggered=alerts_triggered,
            alerts_opened=alerts_opened,
            alerts_resolved=alerts_resolved,
            alerts_deduplicated=deduplicated_count,
            evaluation_time_ms=elapsed_ms
        )

    async def get_active_alert(self, vehicle_id: str, fleet_id: str, alert_type: str) -> Dict[str, Any] | None:
        query = """
            SELECT id, timestamp, metadata
            FROM vehicle_alerts
            WHERE vehicle_id = $1
              AND fleet_id = $2
              AND alert_type = $3
              AND resolved = FALSE
            ORDER BY created_at DESC
            LIMIT 1
        """
        row = await db.fetchrow(query, vehicle_id, fleet_id, alert_type)
        if not row:
            return None
        return dict(row)

    async def update_active_alert(
        self,
        active_alert: Dict[str, Any],
        event_ts: datetime,
        trigger_value: float,
        rule,
        vehicle_id: str,
    ) -> None:
        metadata = self._coerce_metadata(active_alert.get("metadata"))
        occurrence_count = int(metadata.get("occurrence_count", 1)) + 1
        peak_value = float(metadata.get("peak_value", trigger_value))
        if rule.comparison == "gt":
            peak_value = max(peak_value, trigger_value)
        elif rule.comparison == "lt":
            peak_value = min(peak_value, trigger_value)
        else:
            peak_value = trigger_value

        metadata.update(
            {
                "last_value": trigger_value,
                "peak_value": peak_value,
                "occurrence_count": occurrence_count,
                "last_seen_at": event_ts.isoformat(),
            }
        )
        query = """
            UPDATE vehicle_alerts
            SET timestamp = $1, message = $2, metadata = $3
            WHERE id = $4
        """
        await db.execute(
            query,
            event_ts,
            rule.format_message(trigger_value, vehicle_id),
            json.dumps(metadata, cls=DateTimeEncoder),
            active_alert["id"],
        )

    async def resolve_active_alert(
        self,
        active_alert: Dict[str, Any],
        resolved_at: datetime,
        resolved_value: float,
        rule,
        vehicle_id: str,
        fleet_id: str,
    ) -> Alert:
        metadata = self._coerce_metadata(active_alert.get("metadata"))
        metadata.update(
            {
                "resolved_value": resolved_value,
                "resolved_at": resolved_at.isoformat(),
            }
        )
        query = """
            UPDATE vehicle_alerts
            SET resolved = TRUE, resolved_at = $1, metadata = $2
            WHERE id = $3
        """
        await db.execute(
            query,
            resolved_at,
            json.dumps(metadata, cls=DateTimeEncoder),
            active_alert["id"],
        )
        return Alert(
            id=active_alert["id"],
            timestamp=resolved_at,
            vehicle_id=vehicle_id,
            fleet_id=fleet_id,
            alert_type=rule.alert_type,
            severity=rule.severity,
            message=f"Vehicle {vehicle_id} {rule.alert_type.value} resolved (value: {resolved_value})",
            trigger_value=resolved_value,
            threshold_value=rule.threshold,
            event_action="resolved",
            resolved=True,
            resolved_at=resolved_at,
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
                json.dumps(
                    {
                        **alert.to_dict()['metadata'],
                        "opened_at": alert.timestamp.isoformat(),
                        "last_seen_at": alert.timestamp.isoformat(),
                        "last_value": alert.trigger_value,
                        "peak_value": alert.trigger_value,
                        "occurrence_count": 1,
                    },
                    cls=DateTimeEncoder
                ),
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
