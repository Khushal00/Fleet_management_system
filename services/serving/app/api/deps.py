"""
Dependency Injection Module

Provides FastAPI dependencies for:
- Current authenticated user
- Role-based access control
- Tenant context
- Database/Redis access
"""
from typing import Optional
from uuid import UUID
from fastapi import Depends, HTTPException, status, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import verify_token
from app.core.permissions import has_permission, Permission, Role
from app.core.database import get_db_pool
from app.core.redis import get_redis
from app.middleware.auth import get_current_user, require_role, require_any_role
from app.middleware.tenant_isolation import get_tenant_id


# ============================================================================
# USER DEPENDENCIES
# ============================================================================

def get_user(request: Request) -> dict:
    """
    Get current authenticated user from request state.
    
    Raises:
        HTTPException: If user not authenticated
    """
    if not hasattr(request.state, "user") or not request.state.user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated"
        )
    return request.state.user


def get_user_id(user: dict = Depends(get_user)) -> UUID:
    """Get current user ID."""
    try:
        return UUID(user.get("sub"))
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid user ID"
        )


def get_user_role(user: dict = Depends(get_user)) -> str:
    """Get current user role."""
    role = user.get("role")
    if not role:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User role not found"
        )
    return role


def get_user_tenant(user: dict = Depends(get_user)) -> UUID:
    """Get current user's tenant ID (fleet_id)."""
    try:
        return UUID(user.get("tenant_id"))
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid tenant ID"
        )


# ============================================================================
# ROLE-BASED ACCESS CONTROL
# ============================================================================

def require_super_admin(role: str = Depends(get_user_role)):
    """Ensure user is SUPER_ADMIN."""
    if role != "super_admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only SUPER_ADMIN can access this resource"
        )
    return role


def require_fleet_manager(role: str = Depends(get_user_role)):
    """Ensure user is FLEET_MANAGER."""
    if role not in ["super_admin", "fleet_manager"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only FLEET_MANAGER or higher can access this resource"
        )
    return role


def require_dispatcher(role: str = Depends(get_user_role)):
    """Ensure user is DISPATCHER or higher."""
    if role not in ["super_admin", "fleet_manager", "dispatcher"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only DISPATCHER or higher can access this resource"
        )
    return role


# ============================================================================
# PERMISSION-BASED ACCESS CONTROL
# ============================================================================

def check_permission(
    required_permission: Permission
):
    """
    Factory function to create permission checker dependency.
    
    Usage:
        @router.get("/vehicles")
        async def list_vehicles(
            _: None = Depends(check_permission(Permission.VEHICLES_READ))
        ):
            pass
    """
    def _check(role: str = Depends(get_user_role)):
        if not has_permission(Role(role), required_permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing permission: {required_permission.value}"
            )
        return role
    
    return _check


# ============================================================================
# QUERY PARAMETERS DEPENDENCY
# ============================================================================

class PaginationParams:
    """Pagination query parameters."""
    
    def __init__(self, page: int = 1, limit: int = 20):
        self.page = max(1, page)  # Minimum page 1
        self.limit = min(limit, 100)  # Maximum 100 items per page
        self.skip = (self.page - 1) * self.limit
    
    def to_dict(self) -> dict:
        """Convert to dictionary for repository queries."""
        return {
            "skip": self.skip,
            "limit": self.limit,
            "page": self.page
        }


class FilterParams:
    """Filtering query parameters."""
    
    def __init__(
        self,
        status: Optional[str] = None,
        search: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ):
        self.status = status
        self.search = search
        self.start_date = start_date
        self.end_date = end_date
    
    def to_dict(self) -> dict:
        """Convert to dictionary for repository queries."""
        return {
            k: v for k, v in {
                "status": self.status,
                "search": self.search,
                "start_date": self.start_date,
                "end_date": self.end_date
            }.items() if v is not None
        }


# ============================================================================
# CONTEXT DEPENDENCIES
# ============================================================================

class RequestContext:
    """Request context with user and tenant information."""
    
    def __init__(
        self,
        user: dict = Depends(get_user),
        user_id: UUID = Depends(get_user_id),
        tenant_id: UUID = Depends(get_user_tenant),
        role: str = Depends(get_user_role),
    ):
        self.user = user
        self.user_id = user_id
        self.tenant_id = tenant_id
        self.role = role
    
    def has_permission(self, permission: Permission) -> bool:
        """Check if user has permission."""
        return has_permission(Role(self.role), permission)
    
    def is_super_admin(self) -> bool:
        """Check if user is SUPER_ADMIN."""
        return self.role == "super_admin"
    
    def is_fleet_manager(self) -> bool:
        """Check if user is FLEET_MANAGER or higher."""
        return self.role in ["super_admin", "fleet_manager"]
    
    def is_dispatcher(self) -> bool:
        """Check if user is DISPATCHER or higher."""
        return self.role in ["super_admin", "fleet_manager", "dispatcher"]


def get_request_context(
    user: dict = Depends(get_user),
    user_id: UUID = Depends(get_user_id),
    tenant_id: UUID = Depends(get_user_tenant),
    role: str = Depends(get_user_role),
) -> RequestContext:
    """Get request context with all user information."""
    return RequestContext(
        user=user,
        user_id=user_id,
        tenant_id=tenant_id,
        role=role,
    )


async def get_db_connection():
    """
    Get a request-scoped database connection from the shared pool.
    """
    pool = await get_db_pool()
    async with pool.acquire() as conn:
        yield conn


async def get_redis_client():
    """
    Get Redis client if available.
    """
    try:
        client = await get_redis()
    except Exception:
        client = None
    yield client
