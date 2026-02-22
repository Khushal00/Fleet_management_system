#!/usr/bin/env python3
"""
Real-time Queue Monitor

This script monitors the ARQ queue in real-time and shows:
- Queue depth (how many messages are waiting)
- Messages per second being enqueued
- Evidence that ingestion is working

Run this while the vehicle simulator is running to see live evidence.
"""
import asyncio
import sys
from pathlib import Path
from datetime import datetime

# Add app to path
sys.path.insert(0, str(Path(__file__).parent))

from app.queue import queue
from app.config import settings


class QueueMonitor:
    """Monitor ARQ queue in real-time"""
    
    def __init__(self):
        self.previous_count = 0
        self.start_time = None
    
    async def get_stats(self):
        """Get current queue statistics"""
        info = await queue.get_queue_info()
        return info
    
    async def monitor_loop(self, interval: int = 2):
        """
        Monitor queue continuously
        
        Args:
            interval: Seconds between checks
        """
        print("="*70)
        print("📊 ARQ QUEUE MONITOR - Real-time Evidence of Ingestion")
        print("="*70)
        print(f"Queue Name: {settings.arq_queue_name}")
        print(f"Update Interval: {interval} seconds")
        print(f"Press Ctrl+C to stop")
        print("="*70)
        print()
        
        # Header
        print(f"{'Time':<12} {'Queued':<10} {'In Progress':<12} {'Total':<10} {'Rate (msg/s)':<15} {'Status'}")
        print("-"*70)
        
        self.start_time = datetime.now()
        
        try:
            while True:
                stats = await self.get_stats()
                
                current_time = datetime.now().strftime("%H:%M:%S")
                queued = stats.get('queued_jobs', 0)
                in_progress = stats.get('in_progress_jobs', 0)
                total = stats.get('total_pending', 0)
                
                # Calculate rate
                delta = queued - self.previous_count
                rate = delta / interval if interval > 0 else 0
                
                # Status indicator
                if queued > 0:
                    status = "🟢 ACTIVE"
                elif self.previous_count > 0:
                    status = "🟡 DRAINING"
                else:
                    status = "⚪ IDLE"
                
                # Print row
                print(f"{current_time:<12} {queued:<10} {in_progress:<12} {total:<10} {rate:>6.1f}/s        {status}")
                
                self.previous_count = queued
                
                await asyncio.sleep(interval)
                
        except KeyboardInterrupt:
            print("\n" + "="*70)
            print("🛑 Monitoring stopped")
            print("="*70)
    
    async def run(self):
        """Start monitoring"""
        try:
            await queue.connect()
            await self.monitor_loop()
        finally:
            await queue.disconnect()


async def main():
    """Main entry point"""
    monitor = QueueMonitor()
    await monitor.run()


if __name__ == "__main__":
    asyncio.run(main())

