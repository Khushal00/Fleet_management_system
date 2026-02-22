"""
Fleet Monitor - Serving Layer API

FastAPI application entry point.
Handles REST API, GraphQL, and WebSocket connections.
"""
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from strawberry.fastapi import GraphQLRouter

from app.config import settings
from app.core.database import get_db_pool, check_db_health, close_db_pool
from app.core.redis import get_redis, check_redis_health, close_redis
from app.middleware import (
    AuthMiddleware,
    RateLimitMiddleware,
    TenantIsolationMiddleware,
    ErrorHandlerMiddleware,
    RequestLoggingMiddleware,
)
from app.api.v1 import router as api_v1_router
from app.graphql.schema import schema as graphql_schema
from app.graphql.context import get_context as graphql_context
from app.services.realtime_service import realtime_service

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


# ============================================================================
# LIFESPAN - Startup and Shutdown Events
# ============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Manage application lifecycle.
    - Startup: Connect to database and Redis
    - Shutdown: Close connections gracefully
    """
    # STARTUP
    logger.info("🚀 Starting Fleet Monitor Serving Layer...")
    
    try:
        # Initialize database connection pool
        db_pool = await get_db_pool()
        db_health = await check_db_health()
        logger.info(f"✅ Database: {db_health}")
        
        # Initialize Redis connection
        redis = await get_redis()
        redis_health = await check_redis_health()
        logger.info(f"✅ Redis: {redis_health}")

        # Start realtime Redis Pub/Sub fanout
        await realtime_service.start()
        
        logger.info("🎉 Application started successfully!")
        
    except Exception as e:
        logger.error(f"❌ Startup failed: {str(e)}")
        raise
    
    yield
    
    # SHUTDOWN
    logger.info("🛑 Shutting down Fleet Monitor Serving Layer...")
    
    try:
        await realtime_service.stop()
        await close_db_pool()
        await close_redis()
        logger.info("✅ All connections closed")
    except Exception as e:
        logger.error(f"❌ Shutdown error: {str(e)}")


# ============================================================================
# FASTAPI APP INITIALIZATION
# ============================================================================

app = FastAPI(
    title="Fleet Monitor - Serving Layer API",
    description="Read-side API for fleet monitoring system",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)


# ============================================================================
# MIDDLEWARE - Ordered from outermost to innermost
# ============================================================================

# 1. Request Logging (outermost - captures all requests)
app.add_middleware(RequestLoggingMiddleware)

# 2. Error Handler (catches exceptions before returning to user)
app.add_middleware(ErrorHandlerMiddleware)

# 3. Rate Limiting (per-user/IP rate limiting)
redis_client = None

app.add_middleware(RateLimitMiddleware, redis=redis_client)

# 4. Tenant Isolation (enforces multi-tenancy boundaries)
app.add_middleware(TenantIsolationMiddleware)

# 5. Authentication (innermost - validates JWT tokens)
app.add_middleware(AuthMiddleware)

# CORS - Allow cross-origin requests
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["X-Total-Count", "X-Request-ID"],
)

# Trusted Host - Prevent HTTP Host header attacks
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["localhost", "127.0.0.1", "*.localhost"],
)


# ============================================================================
# HEALTH CHECK - Public endpoint
# ============================================================================

@app.get("/health", tags=["System"])
async def health_check():
    """
    Health check endpoint.
    Returns status of all system components.
    """
    try:
        db_health = await check_db_health()
        redis_health = await check_redis_health()
        
        return {
            "status": "healthy",
            "timestamp": __import__('datetime').datetime.utcnow().isoformat(),
            "components": {
                "database": db_health,
                "redis": redis_health,
                "api": "operational"
            }
        }
    except Exception as e:
        logger.error(f"Health check failed: {str(e)}")
        return {
            "status": "degraded",
            "error": str(e),
        }


# ============================================================================
# API ROUTES - Version 1
# ============================================================================

app.include_router(
    api_v1_router.router,
    prefix=settings.api_v1_prefix,
    tags=["v1"]
)

# GraphQL endpoint
graphql_app = GraphQLRouter(graphql_schema, context_getter=graphql_context)
app.include_router(graphql_app, prefix="/graphql", tags=["graphql"])


# ============================================================================
# ROOT ENDPOINT
# ============================================================================

@app.get("/", tags=["System"])
async def root():
    """Root endpoint with API information."""
    return {
        "name": "Fleet Monitor - Serving Layer API",
        "version": "1.0.0",
        "docs": "/docs",
        "redoc": "/redoc",
        "health": "/health",
        "api": f"{settings.api_v1_prefix}/"
    }


# ============================================================================
# 404 HANDLER
# ============================================================================

@app.get("/api/v1", tags=["v1"])
async def api_v1_info():
    """API v1 information."""
    return {
        "version": "1.0.0",
        "endpoints": [
            f"{settings.api_v1_prefix}/auth/* - Authentication",
            f"{settings.api_v1_prefix}/vehicles/* - Vehicle management",
            f"{settings.api_v1_prefix}/fleets/* - Fleet management",
            f"{settings.api_v1_prefix}/alerts/* - Alert management",
            f"{settings.api_v1_prefix}/analytics/* - Analytics & reporting",
            f"{settings.api_v1_prefix}/geospatial/* - Geospatial queries",
            f"{settings.api_v1_prefix}/dispatch/* - Smart dispatch",
        ]
    }


# ============================================================================
# STARTUP/SHUTDOWN LOGGING
# ============================================================================

logger.info(f"""
╔════════════════════════════════════════════════════════════════════╗
║          Fleet Monitor - Serving Layer API                        ║
║                                                                    ║
║  🌐 API Base URL: http://localhost:{settings.api_port}{settings.api_v1_prefix}          ║
║  📚 Documentation: http://localhost:{settings.api_port}/docs                ║
║  🏥 Health Check: http://localhost:{settings.api_port}/health              ║
║                                                                    ║
║  🔐 Security: JWT + RBAC + Rate Limiting                          ║
║  🗄️  Database: PostgreSQL + TimescaleDB + PostGIS                 ║
║  💾 Cache: Redis                                                  ║
║  🏗️  Architecture: Layered (API → Services → Repos → DB)          ║
║                                                                    ║
║  Ready to serve!                                                  ║
╚════════════════════════════════════════════════════════════════════╝
""")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=True,
        log_level="info"
    )
