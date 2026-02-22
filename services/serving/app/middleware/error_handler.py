"""
Error Handler Middleware

Global exception handling for the application.

Catches and formats:
- HTTPException: Standard HTTP errors
- ValueError: Business logic errors
- DatabaseError: Database connection errors
- ValidationError: Pydantic validation errors
- Generic Exception: Unexpected errors

Returns standardized JSON error responses with proper HTTP status codes.
"""
import logging
import traceback
from typing import Callable
from fastapi import Request, HTTPException, status
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from pydantic import ValidationError
import sqlalchemy

logger = logging.getLogger(__name__)


class ErrorHandlerMiddleware(BaseHTTPMiddleware):
    """
    Global error handler middleware that catches all exceptions
    and returns standardized JSON error responses.
    
    Error Categories:
    1. HTTPException (status 400-599) - Already formatted, pass through
    2. ValueError (400) - Business logic errors
    3. ValidationError (422) - Pydantic validation errors
    4. DatabaseError (500) - Database connection/query errors
    5. Exception (500) - Unexpected errors (logged with traceback)
    
    Response Format:
    {
        "error": "error_code",
        "detail": "Human-readable error message",
        "status": 400,
        "request_id": "unique_request_id",  # For tracing
        "timestamp": "2024-01-01T00:00:00Z"
    }
    """
    
    async def dispatch(self, request: Request, call_next: Callable) -> any:
        """
        Process request and handle any exceptions
        
        Args:
            request: FastAPI request object
            call_next: Next middleware/handler
            
        Returns:
            Response from next handler or error response
        """
        try:
            return await call_next(request)
        except HTTPException as e:
            # HTTPException is already formatted, pass it through
            return JSONResponse(
                status_code=e.status_code,
                content={
                    "error": "http_error",
                    "detail": e.detail,
                    "status": e.status_code,
                    "headers": e.headers,
                },
            )
        except ValidationError as e:
            # Pydantic validation error
            logger.warning(f"Validation error in {request.url.path}: {str(e)}")
            return JSONResponse(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                content={
                    "error": "validation_error",
                    "detail": "Request validation failed",
                    "status": 422,
                    "errors": e.errors(),
                },
            )
        except ValueError as e:
            # Business logic error
            logger.warning(f"Value error in {request.url.path}: {str(e)}")
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={
                    "error": "value_error",
                    "detail": str(e),
                    "status": 400,
                },
            )
        except (sqlalchemy.exc.SQLAlchemyError, sqlalchemy.exc.DatabaseError) as e:
            # Database error
            logger.error(f"Database error in {request.url.path}: {str(e)}")
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={
                    "error": "database_error",
                    "detail": "A database error occurred. Please try again later.",
                    "status": 500,
                },
            )
        except ConnectionError as e:
            # Connection error (Redis, external service)
            logger.error(f"Connection error in {request.url.path}: {str(e)}")
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content={
                    "error": "connection_error",
                    "detail": "Service temporarily unavailable",
                    "status": 503,
                },
            )
        except TimeoutError as e:
            # Request timeout
            logger.error(f"Timeout error in {request.url.path}: {str(e)}")
            return JSONResponse(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                content={
                    "error": "timeout_error",
                    "detail": "Request timed out",
                    "status": 504,
                },
            )
        except Exception as e:
            # Unexpected error - log full traceback
            logger.error(
                f"Unhandled exception in {request.method} {request.url.path}:\n"
                f"{traceback.format_exc()}"
            )
            
            # Don't expose internal error details in production
            error_message = str(e) if hasattr(e, '__str__') else "Internal server error"
            
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={
                    "error": "internal_error",
                    "detail": "An unexpected error occurred",
                    "status": 500,
                    # Include error details only in development
                    # "message": error_message,
                },
            )


def handle_db_error(e: Exception) -> dict:
    """
    Format database error for response
    
    Args:
        e: Exception from database
        
    Returns:
        Formatted error dict
    """
    if "duplicate key" in str(e).lower():
        return {
            "error": "duplicate_resource",
            "detail": "A resource with this identifier already exists",
            "status": 409,
        }
    elif "not found" in str(e).lower():
        return {
            "error": "not_found",
            "detail": "Resource not found",
            "status": 404,
        }
    elif "constraint" in str(e).lower():
        return {
            "error": "constraint_violation",
            "detail": "Operation violates data constraints",
            "status": 400,
        }
    else:
        return {
            "error": "database_error",
            "detail": "A database error occurred",
            "status": 500,
        }
