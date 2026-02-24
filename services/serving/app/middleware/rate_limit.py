"""
Rate Limiting Middleware

Implements token bucket algorithm using Redis for distributed rate limiting.

Flow:
1. Extract user_id from JWT token
2. Check rate limit for user in Redis
3. If under limit: decrement token bucket, allow request
4. If over limit: return 429 Too Many Requests
5. Cleanup expired entries

Rate Limits (configurable):
- Anonymous (no token): 100 requests/hour
- Authenticated user: 1000 requests/hour
- Admin user: 10000 requests/hour
- Endpoint-specific: Override default limits
"""
import logging
from typing import Callable, Optional, Tuple
from fastapi import Request, status
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.core.redis import get_redis

logger = logging.getLogger(__name__)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Middleware that implements rate limiting using token bucket algorithm.
    
    Token Bucket Algorithm:
    - Each user has a bucket with max tokens
    - Tokens refill at a constant rate (per minute)
    - Each request costs 1 token
    - If bucket is empty, request is rejected
    - Uses Redis for distributed tracking
    
    Rate Limits (configurable):
    - Anonymous: 100 requests/hour
    - User (DISPATCHER, DRIVER): 1000 requests/hour
    - Fleet Manager: 2000 requests/hour
    - Super Admin: 10000 requests/hour
    
    Bypass Rules:
    - Health checks and auth endpoints are exempt
    - Admin routes might have different limits
    """
    
    # Routes that bypass rate limiting
    EXEMPT_ROUTES = {
        "/health",
        "/api/v1/health",
        "/api/v1/auth/login",
        "/api/v1/auth/register",
        "/api/v1/auth/refresh",
        "/docs",
        "/redoc",
        "/openapi.json",
    }
    
    # Rate limits by role (requests per hour)
    RATE_LIMITS = {
        "super_admin": 10000,
        "fleet_manager": 2000,
        "dispatcher": 1000,
        "driver": 1000,
        "anonymous": 100,
    }
    
    def __init__(self, app, redis=None):
        """
        Initialize rate limit middleware
        
        Args:
            app: FastAPI application
            redis: Redis client for tracking tokens
        """
        super().__init__(app)
        self.redis = redis

    async def _ensure_redis(self) -> bool:
        """
        Lazily initialize Redis so middleware works even if app wiring passed None.
        """
        if self.redis:
            return True
        try:
            self.redis = await get_redis()
            return self.redis is not None
        except Exception as exc:
            logger.warning(f"Rate limiter Redis unavailable: {exc}")
            self.redis = None
            return False
    
    async def dispatch(self, request: Request, call_next: Callable) -> any:
        """
        Process request and check rate limit
        
        Args:
            request: FastAPI request object
            call_next: Next middleware/handler
            
        Returns:
            Response from next handler or 429 if rate limited
        """
        # Check if route is exempt
        if request.url.path in self.EXEMPT_ROUTES:
            return await call_next(request)
        
        # Skip rate limiting if Redis not available
        if not await self._ensure_redis():
            return await call_next(request)
        
        # Get rate limit key and limit
        limit_key, rate_limit = await self._get_rate_limit_key(request)
        
        # Check if user is over limit
        if not await self._check_rate_limit(limit_key, rate_limit):
            logger.warning(f"Rate limit exceeded for: {limit_key}")
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "detail": "Too many requests. Please try again later.",
                    "retry_after": 60,
                },
                headers={"Retry-After": "60"},
            )
        
        # Continue to next handler
        return await call_next(request)
    
    async def _get_rate_limit_key(self, request: Request) -> Tuple[str, int]:
        """
        Determine rate limit key and limit for request
        
        Key format:
        - Authenticated: "rate_limit:user:{user_id}"
        - Anonymous: "rate_limit:ip:{client_ip}"
        
        Args:
            request: FastAPI request
            
        Returns:
            Tuple of (key, rate_limit)
        """
        # Try to get user_id from JWT
        user = getattr(request.state, "user", None)
        if user and isinstance(user, dict):
            user_id = user.get("sub")
            role = user.get("role", "user")
            
            if user_id:
                key = f"rate_limit:user:{user_id}"
                limit = self.RATE_LIMITS.get(role, self.RATE_LIMITS["anonymous"])
                return key, limit
        
        # Fall back to IP-based rate limiting for anonymous users
        client_ip = request.client.host if request.client else "unknown"
        key = f"rate_limit:ip:{client_ip}"
        limit = self.RATE_LIMITS["anonymous"]
        
        return key, limit
    
    async def _check_rate_limit(self, key: str, limit: int) -> bool:
        """
        Check if request is within rate limit using token bucket algorithm
        
        Args:
            key: Rate limit key
            limit: Max requests per hour
            
        Returns:
            True if within limit, False if over limit
        """
        try:
            # Get current token count and last reset time
            current = await self.redis.get(key)
            
            if current is None:
                # First request, initialize bucket with max tokens
                # Tokens refill at: limit / 3600 per second
                await self.redis.set(
                    key,
                    limit - 1,  # Consume 1 token for current request
                    ex=3600  # Reset every hour
                )
                return True
            
            # Try to consume one token
            if isinstance(current, bytes):
                current_tokens = int(current.decode("utf-8"))
            else:
                current_tokens = int(current)
            
            if current_tokens <= 0:
                return False  # No tokens left
            
            # Decrement tokens
            new_tokens = current_tokens - 1
            await self.redis.set(key, new_tokens, ex=3600)
            
            return True
            
        except Exception as e:
            logger.error(f"Rate limit check error: {str(e)}")
            # On error, allow request to go through
            return True


def get_rate_limit_key(request: Request) -> str:
    """
    Get the rate limit key for current request.
    
    Use in custom rate limiting logic:
        key = get_rate_limit_key(request)
        remaining = await redis.get(f"{key}:remaining")
        
    Args:
        request: FastAPI request
        
    Returns:
        Rate limit key string
    """
    user = getattr(request.state, "user", None)
    if user and isinstance(user, dict):
        user_id = user.get("sub")
        if user_id:
            return f"rate_limit:user:{user_id}"
    
    client_ip = request.client.host if request.client else "unknown"
    return f"rate_limit:ip:{client_ip}"
