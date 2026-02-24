#!/usr/bin/env python3
"""
Fleet Monitor - Vehicle Simulator
Simulates 1000+ GPS-tracked vehicles sending telemetry data every 5 seconds.

Usage:
    python scripts/simulate_vehicles.py                    # Console mode (default)
    python scripts/simulate_vehicles.py --verbose          # Verbose console output
    python scripts/simulate_vehicles.py --log-file         # Enable file logging
    python scripts/simulate_vehicles.py --mode http        # HTTP mode (send to ingestion service)
    python scripts/simulate_vehicles.py --vehicles 100     # Custom vehicle count
"""

import asyncio
import sys
import argparse
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from vehicle_simulator.config import config
from vehicle_simulator.orchestrator import SimulationOrchestrator


def parse_args():
    """Parse command line arguments"""
    parser = argparse.ArgumentParser(
        description="Fleet Monitor Vehicle Simulator",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s                          Run in console mode with default settings
  %(prog)s --verbose                Show detailed telemetry in console
  %(prog)s --log-file               Enable file logging
  %(prog)s --mode http              Send telemetry to ingestion service
  %(prog)s --vehicles 100           Simulate 100 vehicles instead of 1000
  %(prog)s --mode all --log-file    Console + HTTP + File logging
        """
    )
    
    parser.add_argument(
        "--mode",
        choices=["console", "file", "http", "all"],
        help="Simulation mode (overrides .env)"
    )
    
    parser.add_argument(
        "--vehicles",
        type=int,
        help="Number of vehicles to simulate (overrides .env)"
    )
    
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Show detailed telemetry output in console"
    )
    
    parser.add_argument(
        "--log-file",
        action="store_true",
        help="Enable file logging (overrides .env)"
    )
    
    parser.add_argument(
        "--interval",
        type=int,
        help="Telemetry interval in seconds (overrides .env)"
    )
    
    parser.add_argument(
        "--anomaly-rate",
        type=float,
        help="Anomaly rate 0.0-1.0 (overrides .env)"
    )

    parser.add_argument(
        "--fleet-id",
        type=str,
        help="Fixed fleet UUID for all telemetry (recommended for serving tenant visibility)"
    )
    
    return parser.parse_args()


def apply_cli_overrides(args):
    """Apply CLI arguments to override config"""
    
    if args.mode:
        config.simulator_mode = args.mode
    
    if args.vehicles:
        config.vehicle_count = args.vehicles
        # Distribute vehicles and keep exact total.
        q, r = divmod(args.vehicles, 4)
        config.fleet_delhi_jaipur_count = q + (1 if r > 0 else 0)
        config.fleet_mumbai_pune_count = q + (1 if r > 1 else 0)
        config.fleet_bangalore_chennai_count = q + (1 if r > 2 else 0)
        config.fleet_hyderabad_vijayawada_count = q

    if args.verbose:
        config.console_verbose = True
    
    if args.log_file:
        config.log_file_enabled = True
    
    if args.interval:
        config.telemetry_interval = args.interval
    
    if args.anomaly_rate is not None:
        config.anomaly_rate = args.anomaly_rate

    if args.fleet_id:
        config.simulator_fleet_id = args.fleet_id


async def main():
    """Main entry point"""
    
    # Parse CLI arguments
    args = parse_args()
    
    # Apply CLI overrides
    apply_cli_overrides(args)
    
    # Print banner
    print("=" * 70)
    print("🚗  Fleet Monitor - Vehicle Simulator")
    print("=" * 70)
    print(f"Mode:              {config.simulator_mode.upper()}")
    print(f"Vehicles:          {config.vehicle_count}")
    print(f"Telemetry Interval: {config.telemetry_interval}s")
    print(f"Anomaly Rate:      {config.anomaly_rate * 100:.1f}%")
    
    if config.simulator_mode in ["http", "all"]:
        print(f"Ingestion URL:     {config.ingestion_url}")
        if config.simulator_fleet_id:
            print(f"Fixed Fleet UUID:  {config.simulator_fleet_id}")
    
    if config.log_file_enabled:
        print(f"Log File:          {config.log_file_path}")
    
    print("=" * 70)
    print()
    
    # Create and initialize orchestrator
    orchestrator = SimulationOrchestrator()
    
    try:
        await orchestrator.initialize()
        await orchestrator.start()
    
    except KeyboardInterrupt:
        print("\n\nReceived interrupt signal...")
    
    except Exception as e:
        print(f"\n[ERROR] Simulation failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    
    finally:
        await orchestrator.stop()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nShutdown complete.")
        sys.exit(0)
