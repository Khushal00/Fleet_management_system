"""
Main orchestrator for managing all vehicle simulation tasks.
"""

import asyncio
import signal
import random
from typing import List
from datetime import datetime

from rich.live import Live

from .config import config
from .routes import get_fleet_routes
from .vehicle import Vehicle
from .http_client import HTTPClient
from .file_logger import FileLogger
from .console_display import ConsoleDisplay


class SimulationOrchestrator:
    """Orchestrates the entire vehicle simulation"""
    
    def __init__(self):
        self.vehicles: List[Vehicle] = []
        self.running = False
        self.http_client = None
        self.file_logger = None
        self.console_display = ConsoleDisplay()
        self._tasks = []
    
    async def initialize(self):
        """Initialize all vehicles and resources"""
        
        # Set random seed if configured
        if config.random_seed is not None:
            random.seed(config.random_seed)
        
        # Validate configuration
        config.validate_config()
        
        # Initialize HTTP client if needed
        if config.simulator_mode in ["http", "all"]:
            self.http_client = HTTPClient()
            await self.http_client.__aenter__()
        
        # Initialize file logger if needed
        if config.simulator_mode in ["file", "all"] or config.log_file_enabled:
            self.file_logger = FileLogger()
            await self.file_logger.__aenter__()
        
        # Create vehicles
        self._create_vehicles()
        
        self.console_display.console.print(
            f"[green]✓[/green] Initialized {len(self.vehicles)} vehicles across {len(get_fleet_routes())} fleets"
        )
    
    def _create_vehicles(self):
        """Create all vehicle instances"""
        
        fleet_routes = get_fleet_routes()
        vehicle_counter = 0
        
        for fleet_name, fleet_config in fleet_routes.items():
            route = fleet_config["route"]
            count = fleet_config["count"]
            
            for i in range(count):
                vehicle_counter += 1
                
                # Generate vehicle ID and registration
                vehicle_id = f"VH-{vehicle_counter:04d}"
                registration = f"{fleet_config['prefix']}-{vehicle_counter:04d}"
                
                # Determine if vehicle is active (moving) or stationary
                is_active = random.random() < config.vehicle_active_ratio
                
                # Create route follower
                route_follower = route.create_follower()
                
                # Get initial position
                initial_position = route_follower.current_position
                
                # Create vehicle
                vehicle = Vehicle(
                    vehicle_id=vehicle_id,
                    fleet_name=fleet_name,
                    registration_number=registration,
                    initial_position=initial_position,
                    route_follower=route_follower,
                    is_active=is_active
                )
                
                self.vehicles.append(vehicle)
    
    async def start(self):
        """Start the simulation"""
        
        self.running = True
        
        # Setup signal handlers for graceful shutdown
        loop = asyncio.get_event_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, lambda: asyncio.create_task(self.stop()))
        
        # Start all vehicle tasks with ramp-up delay
        for i, vehicle in enumerate(self.vehicles):
            task = asyncio.create_task(self._vehicle_loop(vehicle))
            self._tasks.append(task)
            
            # Ramp-up delay to prevent thundering herd
            if i < len(self.vehicles) - 1:
                await asyncio.sleep(config.ramp_up_delay)
        
        # Start console display if in console mode
        if config.simulator_mode in ["console", "all"]:
            await self._run_with_console_display()
        else:
            # Wait for all tasks
            await asyncio.gather(*self._tasks, return_exceptions=True)
    
    async def _run_with_console_display(self):
        """Run simulation with live console display"""
        
        with Live(
            self.console_display.generate_layout(),
            refresh_per_second=1 / config.console_update_interval,
            console=self.console_display.console
        ) as live:
            
            while self.running:
                # Update display
                live.update(self.console_display.generate_layout())
                
                # Update active vehicle count
                active_count = sum(1 for v in self.vehicles if v.state.is_moving)
                self.console_display.update_stats(active_vehicles=active_count)
                
                await asyncio.sleep(config.console_update_interval)
    
    async def _vehicle_loop(self, vehicle: Vehicle):
        """Main loop for a single vehicle"""
        
        try:
            while self.running:
                # Update vehicle state
                vehicle.update_state(config.telemetry_interval)
                
                # Generate telemetry
                telemetry = vehicle.generate_telemetry()
                
                # Check if anomaly was injected
                has_anomaly = self._check_for_anomaly(telemetry)
                
                # Send/log telemetry based on mode
                await self._process_telemetry(telemetry, vehicle, has_anomaly)
                
                # Wait for next interval
                await asyncio.sleep(config.telemetry_interval)
        
        except asyncio.CancelledError:
            # Task cancelled during shutdown
            pass
        except Exception as e:
            self.console_display.console.print(f"[red]Error in vehicle {vehicle.state.vehicle_id}: {e}[/red]")
    
    def _check_for_anomaly(self, telemetry: dict) -> bool:
        """Check if telemetry contains an anomaly"""
        
        if config.anomaly_mode == "disabled":
            return False
        
        # Check against thresholds
        vehicle_state = telemetry.get("vehicle_state", {})
        if vehicle_state.get("engine_temp_celsius", 0) > config.anomaly_overheat_threshold:
            return True
        if vehicle_state.get("fuel_pct", 100) < config.anomaly_critical_fuel_threshold:
            return True
        if vehicle_state.get("speed_kmh", 0) > config.anomaly_critical_speeding_threshold:
            return True
        if vehicle_state.get("battery_voltage", 13) < config.anomaly_critical_battery_threshold:
            return True

        return False

    async def _process_telemetry(self, telemetry: dict, vehicle: Vehicle, has_anomaly: bool):
        """Process telemetry based on configured mode"""

        # Console mode - add to display
        if config.simulator_mode in ["console", "all"]:
            self.console_display.add_telemetry(
                telemetry,
                vehicle.state.vehicle_id,
                vehicle.state.fleet_name,
                has_anomaly
            )

        # HTTP mode - send to ingestion service
        if config.simulator_mode in ["http", "all"] and self.http_client:
            success, error = await self.http_client.send_telemetry(
                telemetry,
                vehicle.state.vehicle_id
            )

            if success:
                self.console_display.update_stats(
                    total_sent=self.console_display.stats["total_sent"] + 1,
                    anomalies_detected=self.console_display.stats["anomalies_detected"] + (1 if has_anomaly else 0),
                )
            else:
                self.console_display.update_stats(
                    total_errors=self.console_display.stats["total_errors"] + 1
                )
                if config.console_verbose and error:
                    self.console_display.console.print(
                        f"[red]HTTP send failed for {vehicle.state.vehicle_id}: {error}[/red]"
                    )

        # File mode - write to file
        if (config.simulator_mode in ["file", "all"] or config.log_file_enabled) and self.file_logger:
            await self.file_logger.write_telemetry(telemetry)

    async def stop(self):
        """Stop the simulation gracefully"""

        if not self.running:
            return

        self.console_display.console.print("\n[yellow]Stopping simulation...[/yellow]")
        self.running = False

        # Cancel all vehicle tasks
        for task in self._tasks:
            task.cancel()

        # Wait for tasks to complete
        await asyncio.gather(*self._tasks, return_exceptions=True)

        # Cleanup resources
        if self.http_client:
            await self.http_client.__aexit__(None, None, None)

        if self.file_logger:
            await self.file_logger.__aexit__(None, None, None)

        # Print final stats
        self._print_final_stats()

    def _print_final_stats(self):
        """Print final statistics"""

        self.console_display.console.print("\n[bold cyan]═══ Simulation Summary ═══[/bold cyan]")
        self.console_display.console.print(f"Total vehicles: {len(self.vehicles)}")
        self.console_display.console.print(f"Total telemetry sent: {self.console_display.stats['total_sent']}")
        self.console_display.console.print(f"Total errors: {self.console_display.stats['total_errors']}")
        self.console_display.console.print(f"Anomalies detected: {self.console_display.stats['anomalies_detected']}")

        if self.http_client:
            http_stats = self.http_client.get_stats()
            self.console_display.console.print(f"\n[bold]HTTP Stats:[/bold]")
            self.console_display.console.print(f"  Success rate: {http_stats['success_rate']*100:.1f}%")
            self.console_display.console.print(f"  Total retries: {http_stats['total_retries']}")

        if self.file_logger:
            file_stats = self.file_logger.get_stats()
            self.console_display.console.print(f"\n[bold]File Stats:[/bold]")
            self.console_display.console.print(f"  Total written: {file_stats['total_written']}")
            self.console_display.console.print(f"  File: {file_stats['current_file']}")

        self.console_display.console.print("\n[green]✓ Simulation stopped successfully[/green]")
