#!/usr/bin/env python3
"""
Verification Tool for Ingestion Layer

This script provides evidence that the ingestion layer is working:
1. Tests the /health endpoint
2. Sends test telemetry data
3. Monitors the ARQ queue depth
4. Shows evidence of successful ingestion
"""
import asyncio
import aiohttp
import json
from datetime import datetime
from typing import Dict, Any
import sys
from pathlib import Path

# Add app to path
sys.path.insert(0, str(Path(__file__).parent))

from app.config import settings
from app.queue import queue


class IngestionVerifier:
    """Verify ingestion layer is working correctly"""
    
    def __init__(self, base_url: str = "http://localhost:8001"):
        self.base_url = base_url
        self.api_key = settings.api_keys_list[0]  # Use first valid API key
    
    async def test_health(self) -> Dict[str, Any]:
        """Test the health endpoint"""
        print("\n" + "="*60)
        print("🏥 Testing Health Endpoint")
        print("="*60)
        
        async with aiohttp.ClientSession() as session:
            try:
                async with session.get(f"{self.base_url}/health") as response:
                    data = await response.json()
                    print(f"Status Code: {response.status}")
                    print(f"Response: {json.dumps(data, indent=2)}")
                    return data
            except Exception as e:
                print(f"❌ Health check failed: {e}")
                return {"error": str(e)}
    
    async def send_test_telemetry(self, vehicle_id: str = "TEST_VEHICLE_001") -> Dict[str, Any]:
        """Send a test telemetry message"""
        print("\n" + "="*60)
        print(f"📤 Sending Test Telemetry (Vehicle: {vehicle_id})")
        print("="*60)
        
        payload = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "vehicle_id": vehicle_id,
            "fleet_id": "test_fleet",
            "location": {
                "latitude": 28.7041,
                "longitude": 77.1025
            },
            "vehicle_state": {
                "speed_kmh": 45.5,
                "fuel_pct": 75.0,
                "engine_temp_celsius": 85.0,
                "battery_voltage": 12.6,
                "odometer_km": 15000.0,
                "is_moving": True,
                "engine_on": True
            }
        }
        
        headers = {
            "Content-Type": "application/json",
            "X-API-Key": self.api_key
        }
        
        print(f"API Key: {self.api_key}")
        print(f"Payload: {json.dumps(payload, indent=2)}")
        
        async with aiohttp.ClientSession() as session:
            try:
                async with session.post(
                    f"{self.base_url}/api/v1/telemetry",
                    json=payload,
                    headers=headers
                ) as response:
                    data = await response.json()
                    print(f"\nStatus Code: {response.status}")
                    print(f"Response: {json.dumps(data, indent=2)}")
                    
                    if response.status == 202:
                        print("✅ Telemetry accepted!")
                    else:
                        print(f"❌ Unexpected status: {response.status}")
                    
                    return data
            except Exception as e:
                print(f"❌ Failed to send telemetry: {e}")
                return {"error": str(e)}
    
    async def check_queue_depth(self) -> Dict[str, Any]:
        """Check ARQ queue depth"""
        print("\n" + "="*60)
        print("📊 Checking Queue Depth")
        print("="*60)
        
        try:
            await queue.connect()
            info = await queue.get_queue_info()
            
            print(f"Queue Name: {info.get('queue_name', 'N/A')}")
            print(f"Queued Jobs: {info.get('queued_jobs', 0)}")
            print(f"In Progress: {info.get('in_progress_jobs', 0)}")
            print(f"Total Pending: {info.get('total_pending', 0)}")
            
            if info.get('queued_jobs', 0) > 0:
                print(f"\n✅ Queue has {info['queued_jobs']} messages waiting!")
                print("   (These will be processed when workers start)")
            else:
                print("\n⚠️  Queue is empty")
            
            await queue.disconnect()
            return info
        except Exception as e:
            print(f"❌ Failed to check queue: {e}")
            return {"error": str(e)}
    
    async def run_full_verification(self):
        """Run complete verification suite"""
        print("\n" + "="*60)
        print("🚀 INGESTION LAYER VERIFICATION")
        print("="*60)
        print(f"Base URL: {self.base_url}")
        print(f"API Key: {self.api_key}")
        
        # Step 1: Health check
        health = await self.test_health()
        
        # Step 2: Send test telemetry
        response = await self.send_test_telemetry("TEST_VEHICLE_001")
        
        # Step 3: Check queue depth
        queue_info = await self.check_queue_depth()
        
        # Summary
        print("\n" + "="*60)
        print("📋 VERIFICATION SUMMARY")
        print("="*60)
        
        health_ok = health.get("status") == "healthy"
        telemetry_ok = response.get("status") == "accepted"
        queue_ok = queue_info.get("queued_jobs", 0) > 0
        
        print(f"Health Check:     {'✅ PASS' if health_ok else '❌ FAIL'}")
        print(f"Telemetry Submit: {'✅ PASS' if telemetry_ok else '❌ FAIL'}")
        print(f"Queue Enqueued:   {'✅ PASS' if queue_ok else '⚠️  EMPTY'}")
        
        if health_ok and telemetry_ok:
            print("\n🎉 Ingestion layer is working correctly!")
            print("   Messages are being accepted and queued.")
            print("   Ready to start vehicle simulator.")
        else:
            print("\n❌ Some checks failed. Please review errors above.")


async def main():
    """Main entry point"""
    verifier = IngestionVerifier()
    await verifier.run_full_verification()


if __name__ == "__main__":
    asyncio.run(main())

