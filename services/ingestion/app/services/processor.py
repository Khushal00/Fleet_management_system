"""
Telemetry Processor - Main Processing Orchestrator

Responsibility:
- Coordinate all processing steps
- Call services in correct order
- Handle errors and logging
- Return processing result
"""
import time
from typing import Dict, Any
from pydantic import BaseModel
from app.services.telemetry_service import TelemetryService
from app.services.live_state_service import LiveStateService
from app.services.alert_service import AlertService
from app.services.pubsub_service import PubSubService


class ProcessingResult(BaseModel):
    """Result of processing one telemetry message"""
    status: str  # "success", "partial", "failed"
    vehicle_id: str
    telemetry_written: bool = False
    state_updated: bool = False
    alerts_created: int = 0
    alerts_resolved: int = 0
    alerts_deduplicated: int = 0
    pubsub_published: bool = False
    processing_time_ms: float = 0.0
    errors: list[str] = []


class TelemetryProcessor:
    """
    Main orchestrator for telemetry processing
    
    Coordinates all processing steps:
    1. Write to TimescaleDB
    2. Update Redis live state
    3. Evaluate alerts
    4. Publish to Pub/Sub
    """
    
    def __init__(self):
        self.telemetry_service = TelemetryService()
        self.live_state_service = LiveStateService()
        self.alert_service = AlertService()
        self.pubsub_service = PubSubService()
    
    async def process(self, payload: Dict[str, Any]) -> ProcessingResult:
        """
        Main processing pipeline
        
        Args:
            payload: Telemetry data dictionary
            
        Returns:
            ProcessingResult with status and metrics
        """
        start_time = time.time()
        
        vehicle_id = payload['vehicle_id']
        fleet_id = payload['fleet_id']
        
        result = ProcessingResult(
            status="success",
            vehicle_id=vehicle_id
        )
        
        # Step 1: Write to TimescaleDB
        try:
            await self.telemetry_service.write_telemetry(payload)
            result.telemetry_written = True
            print(f"  ✓ Telemetry written to database: {vehicle_id}")
        except Exception as e:
            result.errors.append(f"Database write failed: {str(e)}")
            result.status = "failed"
            print(f"  ❌ Database write failed: {e}")
            # Critical error - return early
            result.processing_time_ms = (time.time() - start_time) * 1000
            return result
        
        # Step 2: Update Redis live state
        try:
            await self.live_state_service.update_vehicle_state(vehicle_id, payload)
            result.state_updated = True
            print(f"  ✓ Live state updated: {vehicle_id}")
        except Exception as e:
            result.errors.append(f"State update failed: {str(e)}")
            result.status = "partial"
            print(f"  ⚠️ State update failed: {e}")
        
        # Step 3: Evaluate alerts
        try:
            alert_result = await self.alert_service.evaluate_alerts(payload)
            result.alerts_created = alert_result.alerts_opened
            result.alerts_resolved = alert_result.alerts_resolved
            result.alerts_deduplicated = alert_result.alerts_deduplicated
            
            if result.alerts_created > 0:
                print(f"  🚨 {result.alerts_created} incident(s) opened for {vehicle_id}")

            if result.alerts_resolved > 0:
                print(f"  ✅ {result.alerts_resolved} incident(s) resolved for {vehicle_id}")
                
            # Publish each alert event (opened/resolved) to Pub/Sub
            for alert in alert_result.alerts_triggered:
                try:
                    await self.pubsub_service.publish_alert(fleet_id, alert)
                except Exception as e:
                    print(f"  ⚠️ Alert Pub/Sub failed: {e}")
            
            if result.alerts_deduplicated > 0:
                print(f"  ℹ️ {result.alerts_deduplicated} alert(s) deduplicated for {vehicle_id}")
                
        except Exception as e:
            result.errors.append(f"Alert evaluation failed: {str(e)}")
            result.status = "partial"
            print(f"  ⚠️ Alert evaluation failed: {e}")
        
        # Step 4: Publish telemetry to Pub/Sub
        try:
            await self.pubsub_service.publish_telemetry(fleet_id, payload)
            result.pubsub_published = True
            print(f"  ✓ Published to Pub/Sub: fleet:{fleet_id}:telemetry")
        except Exception as e:
            result.errors.append(f"Pub/Sub publish failed: {str(e)}")
            result.status = "partial"
            print(f"  ⚠️ Pub/Sub publish failed: {e}")
        
        # Calculate processing time
        result.processing_time_ms = (time.time() - start_time) * 1000
        
        print(f"  ⏱️ Processing completed in {result.processing_time_ms:.2f}ms")
        
        return result
