"""
ARQ Worker Runner Script

This script starts ARQ workers to process telemetry jobs from the queue.

Usage:
    python scripts/run_worker.py
    
The worker will:
1. Connect to Redis
2. Connect to TimescaleDB
3. Pull jobs from the queue
4. Process each job using TelemetryProcessor
5. Continue running until stopped (Ctrl+C)

To run multiple workers for scaling:
    # Terminal 1
    python scripts/run_worker.py
    
    # Terminal 2
    python scripts/run_worker.py
    
    # Terminal 3
    python scripts/run_worker.py
"""
import sys
from pathlib import Path

# Add app to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from arq import run_worker
from app.workers.settings import WorkerSettings


if __name__ == '__main__':
    print("="*60)
    print("🚀 Starting ARQ Worker")
    print("="*60)
    print(f"Queue: {WorkerSettings.queue_name}")
    print(f"Max concurrent jobs: {WorkerSettings.max_jobs}")
    print(f"Job timeout: {WorkerSettings.job_timeout}s")
    print(f"Max retries: {WorkerSettings.max_tries}")
    print("="*60)
    print("\nPress Ctrl+C to stop the worker\n")
    
    # Run the worker (this blocks until stopped)
    run_worker(WorkerSettings)

