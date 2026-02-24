"""
Pub/Sub Service - Redis Channel Publishing

Responsibility:
- Publish telemetry to fleet channels
- Publish alerts to fleet channels
- Enable WebSocket fan-out (for serving service)
"""
import json
from typing import Dict, Any
from app.db.redis import cache
from app.schemas.alert import Alert


class PubSubService:
    """Service for publishing messages to Redis Pub/Sub channels"""
    
    async def publish_telemetry(self, fleet_id: str, payload: Dict[str, Any]) -> None:
        """
        Publish telemetry to fleet-specific channel
        
        Args:
            fleet_id: Fleet identifier
            payload: Telemetry data dictionary
            
        Channel pattern: fleet:{fleet_id}:telemetry
        
        This enables the serving service to subscribe and push
        real-time updates to WebSocket clients
        """
        channel = f"fleet:{fleet_id}:telemetry"
        
        # Prepare message (convert datetime to string for JSON serialization)
        message = {
            "type": "telemetry",
            "timestamp": str(payload['timestamp']),
            "vehicle_id": payload['vehicle_id'],
            "fleet_id": payload['fleet_id'],
            "location": payload['location'],
            "vehicle_state": payload['vehicle_state']
        }
        
        try:
            await cache.publish(channel, json.dumps(message))
        except Exception as e:
            print(f"⚠️ Error publishing telemetry to Pub/Sub: {e}")
            # Don't raise - Pub/Sub is not critical for data integrity
    
    async def publish_alert(self, fleet_id: str, alert: Alert) -> None:
        """
        Publish alert to fleet-specific channel
        
        Args:
            fleet_id: Fleet identifier
            alert: Alert domain object
            
        Channel pattern: fleet:{fleet_id}:alerts
        
        This enables the serving service to subscribe and push
        real-time alerts to WebSocket clients
        """
        channel = f"fleet:{fleet_id}:alerts"
        
        # Prepare message
        message = {
            "type": "alert",
            "timestamp": str(alert.timestamp),
            "vehicle_id": alert.vehicle_id,
            "fleet_id": alert.fleet_id,
            "alert_type": alert.alert_type.value,
            "severity": alert.severity.value,
            "message": alert.message,
            "trigger_value": alert.trigger_value,
            "threshold_value": alert.threshold_value,
            "event_action": alert.event_action,
            "resolved": alert.resolved,
            "resolved_at": str(alert.resolved_at) if alert.resolved_at else None,
        }
        
        try:
            await cache.publish(channel, json.dumps(message))
        except Exception as e:
            print(f"⚠️ Error publishing alert to Pub/Sub: {e}")
            # Don't raise - Pub/Sub is not critical for data integrity
