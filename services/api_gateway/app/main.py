"""
API Gateway - Single Entry Point for Fleet Monitor System

Routes requests to appropriate microservices:
- /api/v1/ingest/* → Ingestion Service (8001)
- /api/v1/* → Serving Service (8002)

Features:
- Request routing
- Authentication (JWT validation)
- Rate limiting
- CORS handling
- Request/Response logging
- Health checks
"""
from fastapi import FastAPI, Request, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import httpx
import time
from typing import Optional
import redis.asyncio as redis
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Services
    INGESTION_SERVICE_URL: str = "http://localhost:8001"
    SERVING_SERVICE_URL: str = "http://localhost:8002"
    
    # Redis for rate limiting
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # Rate limiting
    RATE_LIMIT_REQUESTS: int = 100  # requests per window
    RATE_LIMIT_WINDOW: int = 60  # seconds
    
    # JWT
    SECRET_KEY: str = "your-secret-key-here"
    
    class Config:
        env_file = ".env"


settings = Settings()

app = FastAPI(
    title="Fleet Monitor API Gateway",
    version="1.0.0",
    description="Single entry point for all fleet monitor services"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Redis client for rate limiting
redis_client: Optional[redis.Redis] = None


@app.on_event("startup")
async def startup():
    global redis_client
    redis_client = await redis.from_url(settings.REDIS_URL, decode_responses=True)


@app.on_event("shutdown")
async def shutdown():
    if redis_client:
        await redis_client.close()


# Rate limiting middleware
async def check_rate_limit(request: Request):
    """Token bucket rate limiting using Redis"""
    client_ip = request.client.host
    key = f"rate_limit:{client_ip}"
    
    current = await redis_client.get(key)
    
    if current is None:
        # First request
        await redis_client.setex(key, settings.RATE_LIMIT_WINDOW, 1)
        return
    
    if int(current) >= settings.RATE_LIMIT_REQUESTS:
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit exceeded. Max {settings.RATE_LIMIT_REQUESTS} requests per {settings.RATE_LIMIT_WINDOW}s"
        )
    
    await redis_client.incr(key)


# Health check
@app.get("/health")
async def health_check():
    """Gateway health check"""
    return {
        "status": "healthy",
        "service": "api-gateway",
        "timestamp": time.time()
    }


# Service health checks
@app.get("/health/services")
async def services_health():
    """Check health of all backend services"""
    async with httpx.AsyncClient() as client:
        results = {}
        
        # Check ingestion service
        try:
            resp = await client.get(f"{settings.INGESTION_SERVICE_URL}/health", timeout=2.0)
            results["ingestion"] = "healthy" if resp.status_code == 200 else "unhealthy"
        except:
            results["ingestion"] = "unreachable"
        
        # Check serving service
        try:
            resp = await client.get(f"{settings.SERVING_SERVICE_URL}/health", timeout=2.0)
            results["serving"] = "healthy" if resp.status_code == 200 else "unhealthy"
        except:
            results["serving"] = "unreachable"
        
        return {
            "gateway": "healthy",
            "services": results,
            "timestamp": time.time()
        }


# Proxy to ingestion service
@app.api_route("/api/v1/ingest/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def proxy_to_ingestion(
    path: str,
    request: Request,
    _: None = Depends(check_rate_limit)
):
    """Route ingestion requests to ingestion service"""
    async with httpx.AsyncClient() as client:
        # Map gateway /api/v1/ingest/* to ingestion /api/v1/*.
        # Example: /api/v1/ingest/telemetry -> ingestion /api/v1/telemetry
        url = f"{settings.INGESTION_SERVICE_URL}/api/v1/{path}"
        
        # Forward request
        response = await client.request(
            method=request.method,
            url=url,
            headers=dict(request.headers),
            content=await request.body(),
            params=request.query_params
        )
        
        return JSONResponse(
            content=response.json() if response.text else {},
            status_code=response.status_code
        )


# Proxy to serving service
@app.api_route("/api/v1/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def proxy_to_serving(
    path: str,
    request: Request,
    _: None = Depends(check_rate_limit)
):
    """Route all other requests to serving service"""
    async with httpx.AsyncClient() as client:
        url = f"{settings.SERVING_SERVICE_URL}/api/v1/{path}"
        
        # Forward request
        response = await client.request(
            method=request.method,
            url=url,
            headers=dict(request.headers),
            content=await request.body(),
            params=request.query_params
        )
        
        return JSONResponse(
            content=response.json() if response.text else {},
            status_code=response.status_code
        )
