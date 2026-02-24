"""
Rich console display for real-time simulation monitoring.
"""

from datetime import datetime
from typing import Dict, List
from collections import deque
import json

from rich.console import Console
from rich.live import Live
from rich.table import Table
from rich.panel import Panel
from rich.layout import Layout
from rich.text import Text
from rich import box

from .config import config


class ConsoleDisplay:
    """Real-time console display using Rich library"""
    
    def __init__(self):
        self.console = Console()
        self.recent_telemetry = deque(maxlen=config.console_show_recent_count)
        self.start_time = datetime.now()
        self.stats = {
            "total_sent": 0,
            "total_errors": 0,
            "active_vehicles": 0,
            "anomalies_detected": 0
        }
    
    def add_telemetry(self, telemetry: Dict, vehicle_id: str, fleet_name: str, has_anomaly: bool = False):
        """Add telemetry to recent updates"""
        self.recent_telemetry.append({
            "timestamp": datetime.now(),
            "vehicle_id": vehicle_id,
            "fleet_name": fleet_name,
            "telemetry": telemetry,
            "has_anomaly": has_anomaly
        })
        
        self.stats["total_sent"] += 1
        if has_anomaly:
            self.stats["anomalies_detected"] += 1
    
    def update_stats(self, **kwargs):
        """Update statistics"""
        self.stats.update(kwargs)
    
    def generate_layout(self) -> Layout:
        """Generate Rich layout for display"""
        
        layout = Layout()
        layout.split_column(
            Layout(name="header", size=3),
            Layout(name="stats", size=8),
            Layout(name="recent", size=None),
            Layout(name="footer", size=3)
        )
        
        # Header
        layout["header"].update(
            Panel(
                Text("🚗 Fleet Monitor - Vehicle Simulator", justify="center", style="bold cyan"),
                box=box.DOUBLE
            )
        )
        
        # Stats table
        layout["stats"].update(self._generate_stats_table())
        
        # Recent telemetry
        layout["recent"].update(self._generate_recent_table())
        
        # Footer
        runtime = (datetime.now() - self.start_time).total_seconds()
        msg_per_sec = self.stats["total_sent"] / runtime if runtime > 0 else 0
        
        footer_text = Text()
        footer_text.append(f"Runtime: {int(runtime)}s", style="dim")
        footer_text.append(" | ", style="dim")
        footer_text.append(f"Rate: {msg_per_sec:.1f} msg/sec", style="green")
        footer_text.append(" | ", style="dim")
        footer_text.append("Press Ctrl+C to stop", style="yellow")
        
        layout["footer"].update(Panel(footer_text, box=box.SIMPLE))
        
        return layout
    
    def _generate_stats_table(self) -> Table:
        """Generate statistics table"""
        
        table = Table(box=box.ROUNDED, show_header=False, padding=(0, 2))
        table.add_column("Metric", style="cyan", width=25)
        table.add_column("Value", style="bold white", width=20)
        table.add_column("Metric", style="cyan", width=25)
        table.add_column("Value", style="bold white", width=20)
        
        success_rate = (
            (self.stats["total_sent"] - self.stats["total_errors"]) / self.stats["total_sent"] * 100
            if self.stats["total_sent"] > 0 else 0
        )
        
        table.add_row(
            "Active Vehicles",
            f"{self.stats['active_vehicles']}/{config.vehicle_count}",
            "Total Sent",
            str(self.stats["total_sent"])
        )
        
        table.add_row(
            "Errors",
            f"[red]{self.stats['total_errors']}[/red]" if self.stats['total_errors'] > 0 else "0",
            "Success Rate",
            f"[green]{success_rate:.1f}%[/green]"
        )
        
        table.add_row(
            "Anomalies Detected",
            f"[yellow]{self.stats['anomalies_detected']}[/yellow]",
            "Mode",
            config.simulator_mode.upper()
        )
        
        return Panel(table, title="📊 Statistics", border_style="blue")
    
    def _generate_recent_table(self) -> Panel:
        """Generate recent telemetry table"""
        
        if not self.recent_telemetry:
            return Panel(
                Text("Waiting for telemetry data...", style="dim italic", justify="center"),
                title="📡 Recent Telemetry Updates",
                border_style="green"
            )
        
        table = Table(box=box.SIMPLE, show_header=True, padding=(0, 1))
        table.add_column("Time", style="dim", width=8)
        table.add_column("Vehicle", style="cyan", width=12)
        table.add_column("Fleet", style="blue", width=20)
        
        if config.console_verbose:
            table.add_column("Telemetry", style="white", width=60)
        else:
            table.add_column("Speed", style="green", width=10)
            table.add_column("Fuel", style="yellow", width=8)
            table.add_column("Temp", style="red", width=8)
            table.add_column("Status", style="white", width=15)
        
        for item in reversed(list(self.recent_telemetry)):
            time_str = item["timestamp"].strftime("%H:%M:%S")
            vehicle_id_short = item["vehicle_id"][:8]
            telemetry = item["telemetry"]
            
            if config.console_verbose:
                # Verbose mode - show full JSON
                telemetry_str = json.dumps(telemetry, indent=None)[:60] + "..."
                table.add_row(
                    time_str,
                    vehicle_id_short,
                    item["fleet_name"],
                    telemetry_str
                )
            else:
                # Compact mode - show key metrics
                state = telemetry.get("vehicle_state", {})
                speed = f"{state.get('speed_kmh', 0):.1f} km/h"
                fuel = f"{state.get('fuel_pct', 0):.1f}%"
                temp = f"{state.get('engine_temp_celsius', 0):.1f}°C"
                
                # Determine status
                status_parts = []
                if item["has_anomaly"]:
                    status_parts.append("[red]⚠️ ANOMALY[/red]")
                if state.get('speed_kmh', 0) == 0:
                    status_parts.append("[dim]Stationary[/dim]")
                else:
                    status_parts.append("[green]Moving[/green]")
                
                status = " ".join(status_parts) if status_parts else "Normal"
                
                table.add_row(
                    time_str,
                    vehicle_id_short,
                    item["fleet_name"],
                    speed,
                    fuel,
                    temp,
                    status
                )
        
        return Panel(table, title="📡 Recent Telemetry Updates", border_style="green")
