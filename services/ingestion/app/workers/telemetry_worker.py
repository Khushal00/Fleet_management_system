"""
ARQ Worker - Telemetry Processing

Responsibility:
- ARQ job function (thin wrapper)
- Delegates to TelemetryProcessor
- Handles job-level errors
"""
from typing import Dict, Any
from arq import ArqRedis
from app.services.processor import TelemetryProcessor
from app.db.timescale import db
from app.db.redis import cache


# Initialize processor
processor = TelemetryProcessor()


async def startup(ctx: Dict[str, Any]) -> None:
    """
    Worker startup - called once when worker starts
    
    Initialize database connections
    """
    print("🚀 Worker starting up...")
    
    # Connect to TimescaleDB
    await db.connect()
    print("  ✓ TimescaleDB connected")
    
    # Connect to Redis
    await cache.connect()
    print("  ✓ Redis connected")
    
    print("✅ Worker ready to process jobs!")


async def shutdown(ctx: Dict[str, Any]) -> None:
    """
    Worker shutdown - called once when worker stops
    
    Close database connections
    """
    print("🛑 Worker shutting down...")
    
    # Disconnect from TimescaleDB
    await db.disconnect()
    print("  ✓ TimescaleDB disconnected")
    
    # Disconnect from Redis
    await cache.disconnect()
    print("  ✓ Redis disconnected")
    
    print("✅ Worker shutdown complete!")


async def process_telemetry(ctx: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    ARQ job function - called by workers for each job
    
    This is the function that ARQ workers execute.
    It's a thin wrapper that delegates to TelemetryProcessor.
    
    Args:
        ctx: ARQ context (contains redis connection, job info, etc.)
        payload: Telemetry data dictionary
        
    Returns:
        Processing result dictionary
    """
    vehicle_id = payload.get('vehicle_id', 'unknown')
    
    print(f"\n📦 Processing telemetry job for vehicle: {vehicle_id}")
    
    try:
        # Delegate to processor
        result = await processor.process(payload)
        
        # Convert Pydantic model to dict for ARQ
        result_dict = result.model_dump()
        
        if result.status == "success":
            print(f"✅ Job completed successfully: {vehicle_id}")
        elif result.status == "partial":
            print(f"⚠️ Job completed with warnings: {vehicle_id}")
        else:
            print(f"❌ Job failed: {vehicle_id}")
        
        return result_dict
        
    except Exception as e:
        print(f"❌ Job failed with exception: {e}")
        raise  # Re-raise so ARQ can retry if configured

