"""
Telemetry Service - Database Write Logic

Responsibility:
- Write telemetry data to TimescaleDB
- Handle duplicate constraint errors
- Return write confirmation
"""
import json
from typing import Dict, Any
from app.db.timescale import db


class DateTimeEncoder(json.JSONEncoder):
    """Custom JSON encoder that handles datetime objects"""
    def default(self, obj):
        if isinstance(obj, datetime):
            return obj.isoformat()
        return super().default(obj)


from datetime import datetime, timezone


class TelemetryService:
    """Service for writing telemetry data to TimescaleDB"""
    
    async def write_telemetry(self, payload: Dict[str, Any]) -> None:
        """
        Write telemetry data to TimescaleDB hypertable
        
        Args:
            payload: Telemetry data dictionary with keys:
                - timestamp: datetime
                - vehicle_id: str
                - fleet_id: str
                - location: dict (latitude, longitude)
                - vehicle_state: dict (speed_kmh, fuel_pct, etc.)
        
        Raises:
            Exception: If database write fails
        """
        # Extract data from payload
        timestamp = payload.get('timestamp')
        if isinstance(timestamp, str):
            timestamp = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
        elif not isinstance(timestamp, datetime):
            raise ValueError(f"Invalid timestamp type: {type(timestamp)}")
        vehicle_id = payload['vehicle_id']
        fleet_id = payload['fleet_id']
        
        location = payload['location']
        latitude = location['latitude']
        longitude = location['longitude']
        
        vehicle_state = payload['vehicle_state']
        speed_kmh = vehicle_state.get('speed_kmh')
        fuel_pct = vehicle_state.get('fuel_pct')
        engine_temp_celsius = vehicle_state.get('engine_temp_celsius')
        battery_voltage = vehicle_state.get('battery_voltage')
        odometer_km = vehicle_state.get('odometer_km')
        is_moving = vehicle_state.get('is_moving')
        engine_on = vehicle_state.get('engine_on')
        
        # Insert into TimescaleDB
        query = """
            INSERT INTO vehicle_telemetry (
                timestamp, vehicle_id, fleet_id,
                latitude, longitude,
                speed_kmh, fuel_pct, engine_temp_celsius,
                battery_voltage, odometer_km,
                is_moving, engine_on,
                raw_payload
            ) VALUES (
                $1, $2, $3,
                $4, $5,
                $6, $7, $8,
                $9, $10,
                $11, $12,
                $13
            )
            ON CONFLICT (timestamp, vehicle_id) DO NOTHING
        """
        
        try:
            await db.execute(
                query,
                timestamp, vehicle_id, fleet_id,
                latitude, longitude,
                speed_kmh, fuel_pct, engine_temp_celsius,
                battery_voltage, odometer_km,
                is_moving, engine_on,
                json.dumps(payload, cls=DateTimeEncoder)  # Store full payload as JSONB
            )
        except Exception as e:
            print(f"❌ Error writing telemetry to database: {e}")
            raise

