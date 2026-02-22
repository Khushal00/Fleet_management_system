#!/usr/bin/env python3
"""
Load Test for Ingestion Layer

Sends multiple telemetry messages to test throughput and queue accumulation.
This simulates what the vehicle simulator will do.
"""
import asyncio
import aiohttp
import sys
from pathlib import Path
from datetime import datetime
import random

# Add app to path
sys.path.insert(0, str(Path(__file__).parent))

from app.config import settings


async def send_telemetry(session: aiohttp.ClientSession, vehicle_id: str, api_key: str, base_url: str):
    """Send a single telemetry message"""
    payload = {
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "vehicle_id": vehicle_id,
        "fleet_id": "test_fleet",
        "location": {
            "latitude": round(28.7041 + random.uniform(-0.1, 0.1), 6),
            "longitude": round(77.1025 + random.uniform(-0.1, 0.1), 6)
        },
        "vehicle_state": {
            "speed_kmh": round(random.uniform(0, 120), 2),
            "fuel_pct": round(random.uniform(20, 100), 2),
            "engine_temp_celsius": round(random.uniform(70, 95), 2),
            "battery_voltage": round(random.uniform(12.0, 14.5), 2),
            "odometer_km": round(random.uniform(10000, 50000), 2),
            "is_moving": random.choice([True, False]),
            "engine_on": random.choice([True, False])
        }
    }
    
    headers = {
        "Content-Type": "application/json",
        "X-API-Key": api_key
    }
    
    try:
        async with session.post(
            f"{base_url}/api/v1/telemetry",
            json=payload,
            headers=headers
        ) as response:
            return response.status == 202
    except Exception as e:
        print(f"❌ Error sending telemetry: {e}")
        return False


async def load_test(num_vehicles: int = 10, messages_per_vehicle: int = 5, base_url: str = "http://localhost:8001"):
    """
    Run load test
    
    Args:
        num_vehicles: Number of simulated vehicles
        messages_per_vehicle: Messages to send per vehicle
        base_url: Ingestion service URL
    """
    print("="*70)
    print("🚀 INGESTION LAYER LOAD TEST")
    print("="*70)
    print(f"Vehicles: {num_vehicles}")
    print(f"Messages per vehicle: {messages_per_vehicle}")
    print(f"Total messages: {num_vehicles * messages_per_vehicle}")
    print(f"Target URL: {base_url}")
    print("="*70)
    print()
    
    api_key = settings.api_keys_list[0]
    
    success_count = 0
    fail_count = 0
    start_time = datetime.now()
    
    async with aiohttp.ClientSession() as session:
        tasks = []
        
        # Create tasks for all messages
        for vehicle_num in range(num_vehicles):
            vehicle_id = f"LOAD_TEST_V{vehicle_num:03d}"
            
            for msg_num in range(messages_per_vehicle):
                task = send_telemetry(session, vehicle_id, api_key, base_url)
                tasks.append(task)
        
        # Send all messages concurrently
        print(f"📤 Sending {len(tasks)} messages...")
        results = await asyncio.gather(*tasks)
        
        success_count = sum(1 for r in results if r)
        fail_count = len(results) - success_count
    
    end_time = datetime.now()
    duration = (end_time - start_time).total_seconds()
    throughput = len(tasks) / duration if duration > 0 else 0
    
    print()
    print("="*70)
    print("📊 LOAD TEST RESULTS")
    print("="*70)
    print(f"Total Messages:   {len(tasks)}")
    print(f"Successful:       {success_count} ✅")
    print(f"Failed:           {fail_count} ❌")
    print(f"Duration:         {duration:.2f} seconds")
    print(f"Throughput:       {throughput:.1f} messages/second")
    print("="*70)
    
    if success_count == len(tasks):
        print("\n🎉 All messages accepted successfully!")
        print("   Check the queue monitor to see them accumulating.")
    else:
        print(f"\n⚠️  {fail_count} messages failed. Check service logs.")


async def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Load test the ingestion layer")
    parser.add_argument("--vehicles", type=int, default=10, help="Number of vehicles")
    parser.add_argument("--messages", type=int, default=5, help="Messages per vehicle")
    parser.add_argument("--url", type=str, default="http://localhost:8001", help="Service URL")
    
    args = parser.parse_args()
    
    await load_test(args.vehicles, args.messages, args.url)


if __name__ == "__main__":
    asyncio.run(main())

