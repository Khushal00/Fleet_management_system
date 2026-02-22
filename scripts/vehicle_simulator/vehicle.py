"""
Vehicle class representing a single simulated vehicle with state management.
"""

import uuid
from datetime import datetime
from typing import Dict, Optional, Tuple
from dataclasses import dataclass, field
import random

from .config import config
from .movement import RouteFollower
from .telemetry_generator import TelemetryGenerator
from .anomaly_engine import AnomalyEngine


@dataclass
class VehicleState:
    """Current state of a vehicle"""
    vehicle_id: str
    fleet_name: str
    registration_number: str

    # Location
    lat: float
    lng: float

    # Motion
    speed_kmh: float = 0.0
    is_moving: bool = False

    # Engine & Fuel
    engine_on: bool = True
    engine_temp: float = 85.0
    fuel_pct: float = 75.0

    # Electrical
    battery_v: float = 12.6

    # Odometer
    odometer_km: float = 0.0

    # Route following
    route_follower: Optional[RouteFollower] = None

    # Rest/Stop state
    rest_start_time: Optional[datetime] = None
    rest_duration_seconds: int = 0
    rest_reason: str = ""

    # Refueling state
    is_refueling: bool = False
    refuel_start_time: Optional[datetime] = None
    refuel_duration_seconds: int = 0

    # Last update time
    last_update: datetime = field(default_factory=datetime.utcnow)


class Vehicle:
    """Simulates a single vehicle with realistic behavior"""
    
    def __init__(
        self,
        vehicle_id: str,
        fleet_name: str,
        registration_number: str,
        initial_position: Tuple[float, float],
        route_follower: RouteFollower,
        is_active: bool = True
    ):
        self.state = VehicleState(
            vehicle_id=vehicle_id,
            fleet_name=fleet_name,
            registration_number=registration_number,
            lat=initial_position[0],
            lng=initial_position[1],
            route_follower=route_follower,
            is_moving=is_active,
            engine_on=is_active,
            fuel_pct=random.uniform(30.0, 95.0),
            engine_temp=random.uniform(
                config.vehicle_engine_temp_min,
                config.vehicle_engine_temp_max
            ) if is_active else random.uniform(25.0, 40.0),
            odometer_km=random.uniform(10000.0, 150000.0),
            battery_v=random.uniform(12.4, 12.8)
        )

        # If vehicle starts stationary, set initial rest timer
        if not is_active:
            self.state.rest_start_time = datetime.utcnow()
            self.state.rest_duration_seconds = random.randint(
                config.initial_rest_min_duration,
                config.initial_rest_max_duration
            )
            self.state.rest_reason = "initial_rest"

        self.telemetry_generator = TelemetryGenerator()
        self.anomaly_engine = AnomalyEngine()
    
    def update_state(self, time_delta_seconds: float) -> None:
        """Update vehicle state based on time elapsed"""
        
        if not self.state.is_moving:
            # Stationary vehicle
            self._update_stationary_state(time_delta_seconds)
            return
        
        # Moving vehicle
        self._update_moving_state(time_delta_seconds)
    
    def _update_moving_state(self, time_delta_seconds: float) -> None:
        """Update state for a moving vehicle"""

        # Update position along route
        new_position, new_speed = self.state.route_follower.get_next_position(
            time_delta_seconds
        )

        self.state.lat, self.state.lng = new_position
        self.state.speed_kmh = new_speed

        # Calculate distance traveled
        distance_km = (self.state.speed_kmh * time_delta_seconds) / 3600.0
        self.state.odometer_km += distance_km

        # Consume fuel based on distance
        fuel_consumed = distance_km * config.vehicle_fuel_consumption_rate
        self.state.fuel_pct = max(0.0, self.state.fuel_pct - fuel_consumed)

        # BUG FIX #1: Check if fuel depleted - vehicle must stop
        if self.state.fuel_pct <= 0.0:
            self.state.is_moving = False
            self.state.engine_on = False
            self.state.speed_kmh = 0.0
            self.state.fuel_pct = 0.0
            self.state.rest_start_time = datetime.utcnow()
            self.state.rest_reason = "stranded_no_fuel"
            self.state.last_update = datetime.utcnow()
            return

        # BUG FIX #2: Check if fuel is low - trigger refueling
        if self.state.fuel_pct < config.fuel_low_threshold and not self.state.is_refueling:
            # 80% of vehicles refuel properly, 20% don't (anomaly)
            if random.random() < config.refuel_compliance_rate:
                self._start_refueling()
                return

        # Random stops for delivery or breaks
        if random.random() < config.delivery_stop_probability:
            self._start_rest_stop("delivery")
            return

        if random.random() < config.break_stop_probability:
            self._start_rest_stop("driver_break")
            return

        # Engine temperature increases with speed
        target_temp = config.vehicle_engine_temp_min + (
            (self.state.speed_kmh / config.vehicle_max_speed) *
            (config.vehicle_engine_temp_max - config.vehicle_engine_temp_min)
        )
        # Gradual temperature change
        temp_diff = target_temp - self.state.engine_temp
        self.state.engine_temp += temp_diff * 0.1  # 10% adjustment per update

        # Battery stays stable when engine is on
        self.state.battery_v = min(12.8, self.state.battery_v + 0.001)

        self.state.engine_on = True
        self.state.last_update = datetime.utcnow()
    
    def _update_stationary_state(self, time_delta_seconds: float) -> None:
        """Update state for a stationary vehicle"""

        self.state.speed_kmh = 0.0

        # PRIORITY 1: Check if refueling is complete
        if self.state.is_refueling:
            elapsed = (datetime.utcnow() - self.state.refuel_start_time).total_seconds()
            if elapsed >= self.state.refuel_duration_seconds:
                # Refueling complete - resume moving
                self.state.fuel_pct = random.uniform(
                    config.refuel_target_min,
                    config.refuel_target_max
                )
                self.state.is_refueling = False
                self.state.is_moving = True
                self.state.engine_on = True
                self.state.rest_start_time = None
                self.state.rest_reason = ""
                self.state.last_update = datetime.utcnow()
                return

        # PRIORITY 2: Check if stranded (no fuel)
        if self.state.fuel_pct <= 0.0:
            # Vehicle is stranded - cannot move until rescued/refueled
            self.state.engine_on = False
            self.state.rest_reason = "stranded_no_fuel"
            # Stay stopped (emergency situation)
            self.state.last_update = datetime.utcnow()
            return

        # PRIORITY 3: BUG FIX #3 - Check if rest duration is over
        if self.state.rest_start_time is not None:
            elapsed = (datetime.utcnow() - self.state.rest_start_time).total_seconds()

            if elapsed >= self.state.rest_duration_seconds:
                # Rest time is over - resume moving
                self.state.is_moving = True
                self.state.engine_on = True
                self.state.rest_start_time = None
                self.state.rest_reason = ""
                self.state.last_update = datetime.utcnow()
                return

        # Vehicle is still resting - update stationary state
        # Engine might be on or off when stationary
        if self.state.engine_on:
            # Idling - slow fuel consumption
            fuel_consumed = (time_delta_seconds / 3600.0) * 0.5  # 0.5% per hour
            self.state.fuel_pct = max(0.0, self.state.fuel_pct - fuel_consumed)

            # Engine temp decreases slowly
            self.state.engine_temp = max(
                60.0,
                self.state.engine_temp - 0.5
            )
        else:
            # Engine off - temperature drops to ambient
            self.state.engine_temp = max(
                25.0,
                self.state.engine_temp - 1.0
            )

            # Battery drains slowly
            self.state.battery_v = max(11.0, self.state.battery_v - 0.001)

        self.state.last_update = datetime.utcnow()

    def _start_refueling(self) -> None:
        """Vehicle stops to refuel"""
        self.state.is_moving = False
        self.state.engine_on = True  # Engine on while refueling
        self.state.speed_kmh = 0.0
        self.state.is_refueling = True
        self.state.refuel_start_time = datetime.utcnow()
        self.state.refuel_duration_seconds = random.randint(
            config.refuel_min_duration,
            config.refuel_max_duration
        )
        self.state.rest_start_time = datetime.utcnow()
        self.state.rest_reason = "refueling"

    def _start_rest_stop(self, reason: str) -> None:
        """Vehicle stops for delivery, break, or other reason"""
        self.state.is_moving = False
        self.state.engine_on = False
        self.state.speed_kmh = 0.0
        self.state.rest_start_time = datetime.utcnow()

        if reason == "delivery":
            self.state.rest_duration_seconds = random.randint(
                config.delivery_min_duration,
                config.delivery_max_duration
            )
            self.state.rest_reason = "delivery"
        elif reason == "driver_break":
            self.state.rest_duration_seconds = random.randint(
                config.break_min_duration,
                config.break_max_duration
            )
            self.state.rest_reason = "driver_break"
        else:
            # Default rest
            self.state.rest_duration_seconds = random.randint(300, 600)
            self.state.rest_reason = reason

    def generate_telemetry(self) -> Dict:
        """Generate telemetry payload with current state"""
        
        # Generate base telemetry
        telemetry = self.telemetry_generator.generate(self.state)
        
        # Apply anomalies if enabled
        if config.anomaly_mode != "disabled":
            telemetry = self.anomaly_engine.apply_anomaly(telemetry, self.state)
        
        return telemetry

