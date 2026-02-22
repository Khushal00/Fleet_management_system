"""
Live State Service - Redis State Updates

Responsibility:
- Update vehicle live state in Redis
- Set 30-second TTL
- Provide fast reads for dashboard
"""
from typing import Dict, Any
from app.db.redis import cache


class LiveStateService:
    """Service for updating vehicle live state in Redis"""
    
    async def update_vehicle_state(self, vehicle_id: str, payload: Dict[str, Any]) -> None:
        """
        Update Redis hash with latest vehicle state
        
        Args:
            vehicle_id: Vehicle identifier
            payload: Telemetry data dictionary
        
        The state includes:
        - timestamp: Last update time
        - location: Current GPS coordinates
        - speed_kmh: Current speed
        - fuel_pct: Current fuel level
        - engine_temp_celsius: Current engine temperature
        - battery_voltage: Current battery voltage
        - odometer_km: Current odometer reading
        - is_moving: Movement status
        - engine_on: Engine status
        
        TTL: 30 seconds (if no update, vehicle is considered offline)
        """
        # Prepare state data
        location = payload['location']
        vehicle_state = payload['vehicle_state']
        
        state_data = {
            "timestamp": str(payload['timestamp']),
            "fleet_id": payload['fleet_id'],
            "latitude": str(location['latitude']),
            "longitude": str(location['longitude']),
            "speed_kmh": str(vehicle_state.get('speed_kmh', 0)),
            "fuel_pct": str(vehicle_state.get('fuel_pct', 0)),
            "engine_temp_celsius": str(vehicle_state.get('engine_temp_celsius', 0)),
            "battery_voltage": str(vehicle_state.get('battery_voltage', 0)),
            "odometer_km": str(vehicle_state.get('odometer_km', 0)),
            "is_moving": str(vehicle_state.get('is_moving', False)),
            "engine_on": str(vehicle_state.get('engine_on', False))
        }
        
        # Update Redis with 30-second TTL
        try:
            await cache.set_vehicle_state(vehicle_id, state_data, ttl=30)
        except Exception as e:
            print(f"❌ Error updating vehicle state in Redis: {e}")
            raise

