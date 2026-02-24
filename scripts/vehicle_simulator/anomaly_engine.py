"""
Anomaly injection engine for realistic vehicle telemetry anomalies.
"""

import random
from typing import Dict, Any, Optional, List
from .config import config


class AnomalyEngine:
    """Injects anomalies into telemetry data"""
    
    def __init__(self):
        self.anomaly_types = config.get_anomaly_types_list()
        self.anomaly_rate = config.anomaly_rate
        self.mode = config.anomaly_mode

    def apply_anomaly(self, telemetry: Dict[str, Any], vehicle_state) -> Dict[str, Any]:
        """
        Apply anomaly to telemetry if conditions are met.

        Args:
            telemetry: Telemetry dictionary
            vehicle_state: VehicleState object (not used currently)

        Returns:
            Modified telemetry dictionary
        """
        self.inject_anomaly(telemetry)
        return telemetry

    def should_inject_anomaly(self) -> bool:
        """Determine if an anomaly should be injected"""
        if self.mode == "disabled":
            return False
        
        if self.mode == "random":
            return random.random() < self.anomaly_rate
        
        # For scripted mode, would check schedule here
        return False
    
    def inject_anomaly(self, telemetry: Dict[str, Any]) -> Optional[str]:
        """
        Inject an anomaly into telemetry data.
        
        Args:
            telemetry: Telemetry dictionary to modify
            
        Returns:
            Anomaly type that was injected, or None
        """
        if not self.should_inject_anomaly():
            return None
        
        # Choose random anomaly type
        anomaly_type = random.choice(self.anomaly_types)
        
        if anomaly_type == "overheat":
            self._inject_overheat(telemetry)
        elif anomaly_type == "low_fuel":
            self._inject_low_fuel(telemetry)
        elif anomaly_type == "critical_fuel":
            self._inject_critical_fuel(telemetry)
        elif anomaly_type == "speeding":
            self._inject_speeding(telemetry)
        elif anomaly_type == "low_battery":
            self._inject_low_battery(telemetry)
        elif anomaly_type == "critical_battery":
            self._inject_critical_battery(telemetry)
        
        return anomaly_type
    
    def _inject_overheat(self, telemetry: Dict[str, Any]):
        """Inject engine overheat anomaly"""
        # Engine temp between threshold and critical (110-125°C)
        telemetry["vehicle_state"]["engine_temp_celsius"] = round(
            random.uniform(
                config.anomaly_overheat_threshold,
                config.anomaly_overheat_threshold + 15
            ),
            2
        )

    def _inject_low_fuel(self, telemetry: Dict[str, Any]):
        """Inject low fuel warning"""
        # Fuel between critical and low threshold (5-10%)
        telemetry["vehicle_state"]["fuel_pct"] = round(
            random.uniform(
                config.anomaly_critical_fuel_threshold,
                config.anomaly_low_fuel_threshold
            ),
            2
        )

    def _inject_critical_fuel(self, telemetry: Dict[str, Any]):
        """Inject critical fuel level"""
        # Fuel below critical threshold (0-5%)
        telemetry["vehicle_state"]["fuel_pct"] = round(
            random.uniform(0.5, config.anomaly_critical_fuel_threshold),
            2
        )
    
    def _inject_speeding(self, telemetry: Dict[str, Any]):
        """Inject speeding anomaly"""
        # Speed between threshold and critical (100-120 km/h)
        telemetry["vehicle_state"]["speed_kmh"] = round(
            random.uniform(
                config.anomaly_speeding_threshold,
                config.anomaly_critical_speeding_threshold
            ),
            2
        )
    
    def _inject_low_battery(self, telemetry: Dict[str, Any]):
        """Inject low battery voltage"""
        # Battery between critical and low threshold (11.0-11.5V)
        telemetry["vehicle_state"]["battery_voltage"] = round(
            random.uniform(
                config.anomaly_critical_battery_threshold,
                config.anomaly_low_battery_threshold
            ),
            2
        )
        # Usually happens when engine is off
        telemetry["vehicle_state"]["engine_on"] = False

    def _inject_critical_battery(self, telemetry: Dict[str, Any]):
        """Inject critical battery voltage"""
        # Battery below critical threshold (10.0-11.0V)
        telemetry["vehicle_state"]["battery_voltage"] = round(
            random.uniform(10.0, config.anomaly_critical_battery_threshold),
            2
        )
        telemetry["vehicle_state"]["engine_on"] = False
    
    def get_anomaly_severity(self, anomaly_type: str) -> str:
        """Get severity level for anomaly type"""
        critical_types = ["overheat", "critical_fuel", "critical_battery"]
        if anomaly_type in critical_types:
            return "critical"
        return "warning"
    
    def get_anomaly_description(self, anomaly_type: str, value: Any) -> str:
        """Get human-readable description of anomaly"""
        descriptions = {
            "overheat": f"Engine overheating: {value}°C",
            "low_fuel": f"Low fuel: {value}%",
            "critical_fuel": f"Critical fuel level: {value}%",
            "speeding": f"Speeding: {value} km/h",
            "low_battery": f"Low battery: {value}V",
            "critical_battery": f"Critical battery: {value}V",
        }
        return descriptions.get(anomaly_type, f"Anomaly: {anomaly_type}")
