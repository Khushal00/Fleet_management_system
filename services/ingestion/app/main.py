"""
FastAPI application for Ingestion Service
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from datetime import datetime

from app.config import settings
from app.db.timescale import db
from app.db.redis import cache
from app.queue import queue
from app.models import HealthResponse
from app.api import telemetry


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Startup and shutdown events
    
    This runs when the FastAPI app starts and stops
    """
    # Startup
    print("=" * 60)
    print(f"🚀 Starting {settings.service_name} v{settings.service_version}")
    print("=" * 60)
    
    # Connect to databases and queue
    await db.connect()
    await cache.connect()
    await queue.connect()

    print("✅ All connections established")
    print(f"📡 API listening on {settings.api_host}:{settings.api_port}")
    print("=" * 60)
    
    yield
    
    # Shutdown
    print("=" * 60)
    print("🛑 Shutting down...")
    await queue.disconnect()
    await cache.disconnect()
    await db.disconnect()
    print("✅ All connections closed")
    print("=" * 60)


# Create FastAPI app
app = FastAPI(
    title=settings.service_name,
    version=settings.service_version,
    description="Fleet Monitor System - Ingestion Service",
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(telemetry.router, prefix="/api/v1", tags=["telemetry"])


@app.get("/", response_model=HealthResponse)
async def root():
    """Root endpoint"""
    return HealthResponse(
        status="healthy",
        service=settings.service_name,
        version=settings.service_version,
        timestamp=datetime.utcnow(),
        dependencies={
            "redis": "unknown",
            "timescaledb": "unknown",
            "arq_queue": {"status": "unknown"},
        }
    )


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """
    Health check endpoint with dependency status

    Returns:
        - Service status
        - Redis connection status
        - TimescaleDB connection status
        - ARQ queue status and depth
    """
    # Check all dependencies
    redis_ok = await cache.ping()
    queue_ok = await queue.ping()

    # Get queue info
    queue_info = await queue.get_queue_info()

    # Try database ping
    try:
        db_ok = await db.fetchval("SELECT 1") == 1
    except Exception:
        db_ok = False

    # Determine overall status
    all_ok = redis_ok and queue_ok and db_ok
    status_str = "healthy" if all_ok else "degraded"

    return HealthResponse(
        status=status_str,
        service=settings.service_name,
        version=settings.service_version,
        timestamp=datetime.utcnow(),
        dependencies={
            "redis": "connected" if redis_ok else "disconnected",
            "timescaledb": "connected" if db_ok else "disconnected",
            "arq_queue": queue_info
        }
    )
