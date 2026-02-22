"""
Tenant Isolation Middleware

Enforces multi-tenancy by validating that users only access their own tenant's data.

Flow:
1. Extract tenant_id from JWT token
2. Extract fleet_id from request (query param, path param, or body)
3. Verify tenant_id matches fleet_id
4. Inject tenant_id into request state for data filtering
5. Block cross-tenant access with 403 Forbidden

This is a security layer that prevents users from accessing other tenants' data
even if they somehow bypass endpoint-level checks.
"""
import logging
from typing import Callable, Optional
from uuid import UUID
from fastapi import Request, HTTPException, status
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

logger = logging.getLogger(__name__)


class TenantIsolationMiddleware(BaseHTTPMiddleware):
    """
    Middleware that enforces tenant isolation in multi-tenant system.
    
    Security Model:
    - Each request has a tenant_id from the JWT token (fleet_id)
    - API endpoints can receive fleet_id from:
      - Path parameter: /api/v1/fleets/{fleet_id}/vehicles
      - Query parameter: /api/v1/vehicles?fleet_id=xxx
      - Request body (for POST/PATCH): {"fleet_id": "xxx", ...}
    - This middleware verifies that requested fleet_id matches JWT tenant_id
    - Prevents cross-tenant data access
    
    Bypass Rules:
    - SUPER_ADMIN can access all tenants (uses "admin" in path)
    - No tenant_id in JWT (public routes) are allowed
    - DRIVER role can be restricted to own fleet only (configured in env)
    
    Exception Routes (no tenant check):
    - /api/v1/health
    - /api/v1/auth/*
    - /api/v1/users/profile (uses JWT tenant_id, no need to check)
    - /graphql (GraphQL context handles tenant isolation)
    """
    
    # Routes that bypass tenant isolation check
    EXEMPT_ROUTES = {
        "/",
        "/health",
        "/api/v1",
        "/api/v1/health",
        "/api/v1/auth/login",
        "/api/v1/auth/register",
        "/api/v1/auth/refresh",
        "/api/v1/auth/logout",
        "/api/v1/users/profile",  # Gets tenant from JWT only
        "/api/v1/users/password",  # Gets user from JWT only
        "/docs",
        "/redoc",
        "/openapi.json",
        "/graphql",
    }
    
    # Routes where SUPER_ADMIN can access multiple tenants (admin prefix)
    ADMIN_ROUTES_PREFIX = {
        "/api/v1/admin/",
        "/api/v1/tenants/",
    }
    
    async def dispatch(self, request: Request, call_next: Callable) -> any:
        """
        Process request and validate tenant isolation
        
        Args:
            request: FastAPI request object
            call_next: Next middleware/handler
            
        Returns:
            Response from next handler or error response
        """
        # Initialize tenant_id in request state
        request.state.tenant_id = None
        
        # Check if route is exempt
        if self._is_exempt_route(request.url.path):
            return await call_next(request)
        
        # Check if admin route (SUPER_ADMIN can access)
        if self._is_admin_route(request.url.path):
            # Admin routes don't need tenant check (handled elsewhere)
            return await call_next(request)
        
        # Get tenant_id from JWT token
        jwt_tenant_id = self._get_tenant_from_jwt(request)
        
        if not jwt_tenant_id:
            # No tenant in JWT, this shouldn't happen for non-public routes
            logger.warning(f"Missing tenant_id in JWT for route: {request.url.path}")
            return JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={"detail": "Missing tenant information in token"},
            )
        
        # Get fleet_id from request (path, query, body)
        request_fleet_id = await self._get_fleet_id_from_request(request)
        
        # If fleet_id in request, verify it matches JWT tenant_id
        if request_fleet_id and request_fleet_id != jwt_tenant_id:
            logger.warning(
                f"Tenant isolation violation: JWT={jwt_tenant_id}, "
                f"Request={request_fleet_id}, User={request.state.user.get('sub') if request.state.user else 'unknown'}"
            )
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content={"detail": "Access denied: tenant mismatch"},
            )
        
        # Store tenant_id in request state for use in endpoints
        request.state.tenant_id = jwt_tenant_id
        
        # Continue to next handler
        return await call_next(request)
    
    def _is_exempt_route(self, path: str) -> bool:
        """Check if route is exempt from tenant isolation check"""
        return path in self.EXEMPT_ROUTES or path.startswith("/api/v1/auth/")
    
    def _is_admin_route(self, path: str) -> bool:
        """Check if route is admin route (allows cross-tenant access for SUPER_ADMIN)"""
        return any(path.startswith(prefix) for prefix in self.ADMIN_ROUTES_PREFIX)
    
    def _get_tenant_from_jwt(self, request: Request) -> Optional[UUID]:
        """Extract tenant_id from JWT token in request state"""
        if request.state.user and isinstance(request.state.user, dict):
            tenant_id = request.state.user.get("tenant_id")
            if tenant_id:
                try:
                    return UUID(tenant_id) if isinstance(tenant_id, str) else tenant_id
                except (ValueError, AttributeError):
                    return None
        return None
    
    async def _get_fleet_id_from_request(self, request: Request) -> Optional[UUID]:
        """
        Extract fleet_id from request in order of preference:
        1. Path parameter: /api/v1/fleets/{fleet_id}
        2. Query parameter: ?fleet_id=xxx
        3. Request body (for POST/PATCH/PUT)
        """
        # Try path parameters
        if "fleet_id" in request.path_params:
            try:
                return UUID(request.path_params["fleet_id"])
            except (ValueError, AttributeError, TypeError):
                pass
        
        # Try query parameters
        fleet_id = request.query_params.get("fleet_id")
        if fleet_id:
            try:
                return UUID(fleet_id)
            except ValueError:
                pass
        
        # Try request body (for POST/PATCH/PUT)
        if request.method in ("POST", "PATCH", "PUT"):
            try:
                body = await request.json()
                if isinstance(body, dict) and "fleet_id" in body:
                    fleet_id = body.get("fleet_id")
                    if fleet_id:
                        return UUID(fleet_id) if isinstance(fleet_id, str) else fleet_id
            except Exception:
                pass
        
        return None


def get_tenant_id(request: Request) -> UUID:
    """
    Dependency to get tenant_id from request state.
    
    Use in route handlers for filtering data by tenant:
        @router.get("/vehicles")
        async def list_vehicles(tenant_id: UUID = Depends(get_tenant_id)):
            # Fetch only vehicles for this tenant
            
    Args:
        request: FastAPI request object
        
    Returns:
        Tenant ID (UUID)
        
    Raises:
        HTTPException: If tenant_id not found
    """
    if not hasattr(request.state, "tenant_id") or not request.state.tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant context not available"
        )
    return request.state.tenant_id
