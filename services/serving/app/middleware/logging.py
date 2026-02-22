"""
Request Logging Middleware

Logs all HTTP requests and responses for debugging and monitoring.

Logs:
- Request: Method, URL, headers, body (if small)
- Response: Status code, duration, body size
- Performance: Request duration for slow requests

Output Format:
[2024-01-01 12:00:00] GET /api/v1/vehicles - 200 - 145ms - 2.5KB
"""
import logging
import time
from typing import Callable
from uuid import uuid4
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.datastructures import MutableHeaders

logger = logging.getLogger(__name__)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """
    Middleware that logs all HTTP requests and responses.
    
    Logging Format:
    - Request ID: Unique identifier for tracing
    - Method: HTTP method
    - URL: Request URL
    - Status: Response status code
    - Duration: Request processing time
    - Size: Response body size
    
    Performance Alerts:
    - Requests > 5 seconds logged as WARNING
    - Requests > 10 seconds logged as ERROR
    """
    
    # Routes to exclude from detailed logging (too noisy)
    EXCLUDE_DETAILED_LOGGING = {
        "/health",
        "/metrics",
        "/docs",
        "/redoc",
        "/openapi.json",
    }
    
    async def dispatch(self, request: Request, call_next: Callable) -> any:
        """
        Process request and log with response details
        
        Args:
            request: FastAPI request object
            call_next: Next middleware/handler
            
        Returns:
            Response from next handler
        """
        # Generate unique request ID for tracing
        request_id = str(uuid4())
        request.state.request_id = request_id
        
        # Add request ID to response headers for tracing
        start_time = time.time()
        
        # Log request
        self._log_request(request, request_id)
        
        try:
            # Call next handler
            response = await call_next(request)
        except Exception as e:
            # Log error and re-raise
            duration = (time.time() - start_time) * 1000  # Convert to ms
            logger.error(
                f"[{request_id}] {request.method} {request.url.path} "
                f"ERROR {duration:.1f}ms - {str(e)}"
            )
            raise
        
        # Log response
        duration = (time.time() - start_time) * 1000  # Convert to ms
        response.headers["X-Request-ID"] = request_id
        
        self._log_response(
            request,
            response.status_code,
            duration,
            request_id
        )
        
        return response
    
    def _log_request(self, request: Request, request_id: str):
        """Log incoming request"""
        try:
            # Don't log sensitive routes in detail
            if request.url.path in self.EXCLUDE_DETAILED_LOGGING:
                return
            
            # Log basic request info
            user_id = "anonymous"
            if request.state.user and isinstance(request.state.user, dict):
                user_id = request.state.user.get("sub", "unknown")
            
            logger.info(
                f"[{request_id}] {request.method} {request.url.path} "
                f"User: {user_id}"
            )
            
            # Log query parameters if present
            if request.query_params:
                logger.debug(f"[{request_id}] Query: {dict(request.query_params)}")
            
            # Log headers (excluding sensitive ones)
            sensitive_headers = {"authorization", "cookie", "x-api-key"}
            safe_headers = {
                k: v for k, v in request.headers.items()
                if k.lower() not in sensitive_headers
            }
            if safe_headers:
                logger.debug(f"[{request_id}] Headers: {dict(safe_headers)}")
                
        except Exception as e:
            logger.debug(f"Error logging request: {str(e)}")
    
    def _log_response(
        self,
        request: Request,
        status_code: int,
        duration: float,
        request_id: str
    ):
        """Log response with status and duration"""
        try:
            # Determine log level based on status code
            if status_code >= 500:
                log_func = logger.error
            elif status_code >= 400:
                log_func = logger.warning
            else:
                log_func = logger.info
            
            # Determine log level based on duration
            if duration > 10000:  # > 10 seconds
                log_func = logger.error
            elif duration > 5000:  # > 5 seconds
                log_func = logger.warning
            
            # Format duration
            if duration < 1000:
                duration_str = f"{duration:.1f}ms"
            else:
                duration_str = f"{duration / 1000:.2f}s"
            
            # Log response
            log_func(
                f"[{request_id}] {request.method} {request.url.path} "
                f"→ {status_code} {duration_str}"
            )
            
        except Exception as e:
            logger.debug(f"Error logging response: {str(e)}")


def get_request_id(request: Request) -> str:
    """
    Get unique request ID for tracing.
    
    Use in logging:
        request_id = get_request_id(request)
        logger.info(f"[{request_id}] Custom log message")
    
    Args:
        request: FastAPI request
        
    Returns:
        Request ID string (UUID)
    """
    if hasattr(request.state, "request_id"):
        return request.state.request_id
    return "unknown"
