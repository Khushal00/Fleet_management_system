"""
ARQ Queue Setup for Ingestion Layer

This module handles:
1. ARQ connection pool creation
2. Enqueueing telemetry messages
3. Queue health monitoring

NOTE: Workers are NOT implemented here - they will be in app/workers/
This is ONLY for the ingestion layer to enqueue messages.
"""
import arq
from arq.connections import ArqRedis, create_pool
from typing import Optional, Any, Dict
from app.config import settings


class TelemetryQueue:
    """ARQ Queue manager for telemetry ingestion"""
    
    def __init__(self):
        self.pool: Optional[ArqRedis] = None
    
    async def connect(self):
        """Create ARQ connection pool"""
        if self.pool is None:
            print(f"🔌 Connecting to ARQ queue at {settings.redis_host}:{settings.redis_port}...")
            self.pool = await create_pool(
                arq.connections.RedisSettings(
                    host=settings.redis_host,
                    port=settings.redis_port,
                    database=settings.redis_db
                )
            )
            print("✅ ARQ queue connection pool created")
    
    async def disconnect(self):
        """Close ARQ connection pool"""
        if self.pool is not None:
            await self.pool.close()
            self.pool = None
            print("🔌 ARQ queue connection pool closed")
    
    async def enqueue_telemetry(self, payload: Dict[str, Any]) -> str:
        """
        Enqueue telemetry data for processing
        
        Args:
            payload: Telemetry data dictionary
            
        Returns:
            Job ID from ARQ
            
        Note:
            The actual worker function 'process_telemetry' will be implemented later.
            For now, messages will just accumulate in the queue.
        """
        if self.pool is None:
            raise RuntimeError("Queue not connected. Call connect() first.")
        
        # Enqueue the job
        # The worker function 'process_telemetry' doesn't exist yet - that's OK!
        # Messages will stay in the queue until workers are started
        job = await self.pool.enqueue_job(
            "process_telemetry",  # Function name (will be implemented in workers)
            payload,              # Payload to process
            _queue_name=settings.arq_queue_name
        )
        
        return job.job_id
    
    async def get_queue_info(self) -> Dict[str, Any]:
        """
        Get queue statistics
        
        Returns:
            Dictionary with queue depth and other stats
        """
        if self.pool is None:
            return {"status": "disconnected"}
        
        try:
            # Get queue length
            queue_key = f"arq:queue:{settings.arq_queue_name}"
            queue_length = await self.pool.llen(queue_key)
            
            # Get in-progress jobs
            in_progress_key = f"arq:in-progress:{settings.arq_queue_name}"
            in_progress = await self.pool.zcard(in_progress_key)
            
            return {
                "status": "connected",
                "queue_name": settings.arq_queue_name,
                "queued_jobs": queue_length,
                "in_progress_jobs": in_progress,
                "total_pending": queue_length + in_progress
            }
        except Exception as e:
            return {
                "status": "error",
                "error": str(e)
            }
    
    async def ping(self) -> bool:
        """Check if queue connection is alive"""
        if self.pool is None:
            return False
        try:
            await self.pool.ping()
            return True
        except Exception:
            return False


# Global queue instance
queue = TelemetryQueue()

