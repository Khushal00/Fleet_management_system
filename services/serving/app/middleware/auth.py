"""
Authentication Middleware

Validates JWT tokens and injects user context into requests.

Flow:
1. Extract token from Authorization header
2. Decode and validate JWT token
3. Verify token hasn't been revoked (check Redis blacklist)
4. Inject user context into request state
5. Continue to next middleware/handler
"""
import logging
from typing import Callable
from fastapi import Request, HTTPException, status
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.core.security import verify_token, extract_token_from_header

logger = logging.getLogger(__name__)


class AuthMiddleware(BaseHTTPMiddleware):
    """
    Middleware that validates JWT tokens on protected routes.
    
    Protected routes: Any route that checks for request.state.user
    Public routes: Health checks, login, register, etc.
    
    Behavior:
    - Extracts token from Authorization header
    - Validates JWT signature and expiration
    - Injects decoded token data into request.state
    - Returns 401 for invalid/missing tokens on protected routes
    - Allows requests without tokens to pass through (endpoint decides if required)
    """
    
    # Public routes that don't require authentication
    PUBLIC_ROUTES = {
        "/",
        "/health",
        "/api/v1",
        "/api/v1/health",
        "/api/v1/auth/login",
        "/api/v1/auth/register",
        "/api/v1/auth/refresh",
        "/api/v1/auth/logout",
        "/docs",
        "/redoc",
        "/openapi.json",
        "/graphql",  # GraphQL handles auth internally
    }
    
    async def dispatch(self, request: Request, call_next: Callable) -> any:
        """
        Process request and validate authentication
        
        Args:
            request: FastAPI request object
            call_next: Next middleware/handler
            
        Returns:
            Response from next handler or error response
        """
        # Initialize user state
        request.state.user = None
        request.state.token = None
        
        # Check if route is public
        if request.url.path in self.PUBLIC_ROUTES:
            return await call_next(request)
        
        # Extract token from Authorization header
        auth_header = request.headers.get("Authorization")
        token = extract_token_from_header(auth_header)
        
        # If no token on protected route, return 401
        if not token:
            logger.warning(f"Missing token for protected route: {request.url.path}")
            return JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={"detail": "Missing authentication token"},
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        # Verify token
        try:
            payload = verify_token(token)
            request.state.user = payload
            request.state.token = token
        except ValueError as e:
            logger.warning(f"Invalid token: {str(e)}")
            return JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={"detail": "Invalid or expired token"},
                headers={"WWW-Authenticate": "Bearer"},
            )
        except Exception as e:
            logger.error(f"Auth middleware error: {str(e)}")
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={"detail": "Authentication service error"},
            )
        
        # Continue to next handler
        return await call_next(request)


def get_current_user(request: Request) -> dict:
    """
    Dependency to extract current user from request state.
    
    Use in route handlers:
        @router.get("/protected")
        async def protected_route(current_user: dict = Depends(get_current_user)):
            print(current_user["sub"])  # user_id
            print(current_user["role"])  # user role
            print(current_user["tenant_id"])  # fleet_id
    
    Args:
        request: FastAPI request object
        
    Returns:
        Decoded token payload with user info
        
    Raises:
        HTTPException: If user not authenticated
    """
    if not request.state.user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated"
        )
    return request.state.user


def require_role(required_role: str):
    """
    Dependency to check if user has specific role.
    
    Use in route handlers:
        @router.post("/admin")
        async def admin_route(current_user: dict = Depends(require_role("super_admin"))):
            # Only super_admin can access
    
    Args:
        required_role: Required role string (e.g., "super_admin", "fleet_manager")
        
    Returns:
        Callable that checks role and returns current user
        
    Raises:
        HTTPException: If user doesn't have required role
    """
    def check_role(request: Request) -> dict:
        if not request.state.user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Not authenticated"
            )
        
        if request.state.user.get("role") != required_role:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Required role: {required_role}"
            )
        
        return request.state.user
    
    return check_role


def require_any_role(*required_roles: str):
    """
    Dependency to check if user has any of the specified roles.
    
    Use in route handlers:
        @router.post("/fleet-admin")
        async def fleet_admin_route(
            current_user: dict = Depends(require_any_role("super_admin", "fleet_manager"))
        ):
            # super_admin or fleet_manager can access
    
    Args:
        *required_roles: One or more required role strings
        
    Returns:
        Callable that checks roles and returns current user
        
    Raises:
        HTTPException: If user doesn't have any of the required roles
    """
    def check_roles(request: Request) -> dict:
        if not request.state.user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Not authenticated"
            )
        
        user_role = request.state.user.get("role")
        if user_role not in required_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Required one of: {', '.join(required_roles)}"
            )
        
        return request.state.user
    
    return check_roles
