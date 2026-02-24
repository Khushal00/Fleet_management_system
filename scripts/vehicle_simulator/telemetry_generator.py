"""
Telemetry data generation with realistic vehicle behavior.
"""

import random
from datetime import datetime, timezone
from typing import Dict, Any
import uuid
from .config import config


class TelemetryGenerator:
    """Generates realistic telemetry data"""

    def __init__(self):
        self.config = config

    def generate(self, vehicle_state):
        """
        Generate telemetry from VehicleState object.

        Args:
            vehicle_state: VehicleState object

        Returns:
            Telemetry dictionary
        """
        return self.generate_telemetry(
            vehicle_id=vehicle_state.vehicle_id,
            lat=vehicle_state.lat,
            lng=vehicle_state.lng,
            speed_kmh=vehicle_state.speed_kmh,
            fuel_pct=vehicle_state.fuel_pct,
            engine_temp=vehicle_state.engine_temp,
            engine_on=vehicle_state.engine_on,
            battery_v=vehicle_state.battery_v,
            odometer_km=vehicle_state.odometer_km
        )

    def generate_telemetry(
        self,
        vehicle_id: str,
        lat: float,
        lng: float,
        speed_kmh: float,
        fuel_pct: float,
        engine_temp: float,
        engine_on: bool,
        battery_v: float,
        odometer_km: float
    ) -> Dict[str, Any]:
        """
        Generate telemetry payload in the format expected by ingestion service.

        Format matches TelemetryPayload model:
        {
          "timestamp": "2024-01-15T10:23:45.123Z",
          "vehicle_id": "VH-MH-4821",
          "fleet_id": "fleet_mumbai_pune",
          "location": {
            "latitude": 19.0760,
            "longitude": 72.8777
          },
          "vehicle_state": {
            "speed_kmh": 42.5,
            "fuel_pct": 68.2,
            "engine_temp_celsius": 91.4,
            "battery_voltage": 12.8,
            "odometer_km": 84521,
            "is_moving": true,
            "engine_on": true
          }
        }
        """
        # Generate timestamp in ISO format with timezone
        timestamp = datetime.now(timezone.utc).isoformat()

        # Ingestion API now requires UUIDs for both vehicle_id and fleet_id.
        vehicle_uuid = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"vehicle:{vehicle_id}"))
        if config.simulator_fleet_id:
            fleet_id = config.simulator_fleet_id
        else:
            state_code = vehicle_id[:2] if len(vehicle_id) >= 2 else "DL"
            fleet_name_map = {
                "DL": "fleet_delhi_jaipur",
                "MH": "fleet_mumbai_pune",
                "KA": "fleet_bangalore_chennai",
                "AP": "fleet_hyderabad_vijayawada",
            }
            fleet_name = fleet_name_map.get(state_code, "fleet_delhi_jaipur")
            fleet_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"fleet:{fleet_name}"))

        # Determine if moving (speed > 1 km/h)
        is_moving = speed_kmh > 1.0

        telemetry = {
            "timestamp": timestamp,
            "vehicle_id": vehicle_uuid,
            "fleet_id": fleet_id,
            "location": {
                "latitude": round(lat, 7),  # GPS precision ~1cm
                "longitude": round(lng, 7)
            },
            "vehicle_state": {
                "speed_kmh": round(speed_kmh, 2),
                "fuel_pct": round(fuel_pct, 2),
                "engine_temp_celsius": round(engine_temp, 2),
                "battery_voltage": round(battery_v, 2),
                "odometer_km": round(odometer_km, 2),
                "is_moving": is_moving,
                "engine_on": engine_on
            }
        }
        
        return telemetry
    
    def calculate_fuel_consumption(
        self,
        current_fuel: float,
        speed_kmh: float,
        time_delta_seconds: float,
        engine_on: bool
    ) -> float:
        """
        Calculate fuel consumption based on speed and time.
        
        Args:
            current_fuel: Current fuel percentage
            speed_kmh: Current speed
            time_delta_seconds: Time elapsed
            engine_on: Whether engine is running
            
        Returns:
            New fuel percentage
        """
        if not engine_on or current_fuel <= 0:
            return max(0, current_fuel)
        
        # Base consumption rate (liters per hour at idle)
        idle_consumption = 0.5  # L/h
        
        # Speed-based consumption (simplified model)
        # Higher speeds = more fuel consumption
        speed_factor = 1 + (speed_kmh / 100)  # 1x at 0 km/h, 2x at 100 km/h
        
        # Calculate consumption in liters per hour
        consumption_lph = idle_consumption * speed_factor
        
        # Convert to percentage (assuming 50L tank)
        tank_capacity = 50  # liters
        consumption_pct_per_hour = (consumption_lph / tank_capacity) * 100
        
        # Calculate consumption for time delta
        hours = time_delta_seconds / 3600
        fuel_consumed = consumption_pct_per_hour * hours
        
        new_fuel = current_fuel - fuel_consumed
        return max(0, new_fuel)
    
    def calculate_engine_temp(
        self,
        current_temp: float,
        speed_kmh: float,
        engine_on: bool,
        ambient_temp: float = 30.0
    ) -> float:
        """
        Calculate engine temperature based on speed and state.
        
        Args:
            current_temp: Current engine temperature
            speed_kmh: Current speed
            engine_on: Whether engine is running
            ambient_temp: Ambient temperature (default 30°C for India)
            
        Returns:
            New engine temperature
        """
        if not engine_on:
            # Engine cooling down towards ambient
            cooling_rate = 0.5  # degrees per update
            if current_temp > ambient_temp:
                return max(ambient_temp, current_temp - cooling_rate)
            return current_temp
        
        # Target temp based on speed
        if speed_kmh == 0:
            # Idling
            target_temp = random.uniform(
                self.config.vehicle_engine_temp_min,
                self.config.vehicle_engine_temp_min + 5
            )
        else:
            # Moving - higher speed = higher temp (up to a point)
            speed_factor = min(speed_kmh / 80, 1.2)  # Cap at 1.2x
            target_temp = random.uniform(
                self.config.vehicle_engine_temp_min,
                self.config.vehicle_engine_temp_max
            ) * speed_factor
        
        # Gradually move towards target
        if current_temp < target_temp:
            return min(target_temp, current_temp + 0.3)
        else:
            return max(target_temp, current_temp - 0.2)
