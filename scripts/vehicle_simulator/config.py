"""
Configuration management for vehicle simulator.
Loads settings from .env file using pydantic-settings.
"""

from typing import Optional, List
from pydantic_settings import BaseSettings
from pydantic import Field, field_validator
import os


class SimulatorConfig(BaseSettings):
    """Configuration for vehicle simulator loaded from .env file"""
    
    # Simulation Settings
    simulator_mode: str = Field(default="console", description="Mode: console, file, http, all")
    vehicle_count: int = Field(default=1000, description="Total vehicles to simulate")
    telemetry_interval: int = Field(default=5, description="Seconds between telemetry messages")
    ramp_up_delay: float = Field(default=0.01, description="Delay between starting vehicles")
    
    # Fleet Configuration
    fleet_delhi_jaipur_count: int = Field(default=250)
    fleet_mumbai_pune_count: int = Field(default=300)
    fleet_bangalore_chennai_count: int = Field(default=250)
    fleet_hyderabad_vijayawada_count: int = Field(default=200)
    
    # HTTP Mode Settings
    ingestion_url: str = Field(default="http://localhost:8001/api/v1/telemetry")
    api_key: str = Field(default="fleet_delhi_jaipur_key", description="API key for authentication")
    simulator_fleet_id: str = Field(
        default="",
        description="Optional fixed fleet UUID to use for all simulated vehicles (recommended for serving layer demo)"
    )
    http_timeout: int = Field(default=5)
    http_retry_attempts: int = Field(default=3)
    http_retry_delay: int = Field(default=1)
    
    # File Logging Settings
    log_file_enabled: bool = Field(default=False)
    log_file_path: str = Field(default="logs/telemetry.jsonl")
    log_file_rotation_mb: int = Field(default=100)
    
    # Console Display Settings
    console_update_interval: int = Field(default=1)
    console_show_recent_count: int = Field(default=10)
    console_verbose: bool = Field(default=False)
    
    # Anomaly Simulation
    anomaly_mode: str = Field(default="random", description="Mode: random, scripted, disabled")
    anomaly_rate: float = Field(default=0.2, description="Percentage of messages with anomalies")
    anomaly_types: str = Field(
        default="overheat,low_fuel,speeding,low_battery,critical_fuel,critical_battery"
    )
    
    # Anomaly Thresholds
    anomaly_overheat_threshold: float = Field(default=110.0)
    anomaly_low_fuel_threshold: float = Field(default=10.0)
    anomaly_critical_fuel_threshold: float = Field(default=5.0)
    anomaly_speeding_threshold: float = Field(default=100.0)
    anomaly_critical_speeding_threshold: float = Field(default=120.0)
    anomaly_low_battery_threshold: float = Field(default=11.5)
    anomaly_critical_battery_threshold: float = Field(default=11.0)
    
    # Vehicle Behavior
    vehicle_active_ratio: float = Field(default=0.7)
    vehicle_min_speed: float = Field(default=20.0)
    vehicle_max_speed: float = Field(default=100.0)
    vehicle_fuel_consumption_rate: float = Field(default=0.08)
    vehicle_engine_temp_min: float = Field(default=80.0)
    vehicle_engine_temp_max: float = Field(default=95.0)

    # Fuel Management
    fuel_low_threshold: float = Field(default=10.0)
    fuel_critical_threshold: float = Field(default=5.0)
    refuel_compliance_rate: float = Field(default=0.8)
    refuel_min_duration: int = Field(default=300)
    refuel_max_duration: int = Field(default=600)
    refuel_target_min: float = Field(default=85.0)
    refuel_target_max: float = Field(default=95.0)

    # Rest Behavior
    initial_rest_min_duration: int = Field(default=300)
    initial_rest_max_duration: int = Field(default=1800)
    delivery_stop_probability: float = Field(default=0.01)
    delivery_min_duration: int = Field(default=180)
    delivery_max_duration: int = Field(default=600)
    break_stop_probability: float = Field(default=0.005)
    break_min_duration: int = Field(default=600)
    break_max_duration: int = Field(default=1800)
    
    # Misc
    random_seed: Optional[int] = Field(default=None)
    timezone: str = Field(default="Asia/Kolkata")

    @field_validator("random_seed", mode="before")
    @classmethod
    def validate_random_seed(cls, v):
        """Handle empty string for random_seed"""
        if v == "" or v is None:
            return None
        return int(v)
    
    @field_validator("simulator_mode")
    @classmethod
    def validate_mode(cls, v: str) -> str:
        valid_modes = ["console", "file", "http", "all"]
        if v not in valid_modes:
            raise ValueError(f"simulator_mode must be one of {valid_modes}")
        return v
    
    @field_validator("anomaly_mode")
    @classmethod
    def validate_anomaly_mode(cls, v: str) -> str:
        valid_modes = ["random", "scripted", "disabled"]
        if v not in valid_modes:
            raise ValueError(f"anomaly_mode must be one of {valid_modes}")
        return v
    
    @field_validator("anomaly_rate")
    @classmethod
    def validate_anomaly_rate(cls, v: float) -> float:
        if not 0.0 <= v <= 1.0:
            raise ValueError("anomaly_rate must be between 0.0 and 1.0")
        return v
    
    def get_anomaly_types_list(self) -> List[str]:
        """Parse comma-separated anomaly types into list"""
        return [t.strip() for t in self.anomaly_types.split(",") if t.strip()]

    def validate_config(self) -> None:
        """Validate configuration (already done by validators)"""
        pass

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False
        extra = "ignore"  # Ignore extra fields from .env file


# Global config instance
config = SimulatorConfig()
