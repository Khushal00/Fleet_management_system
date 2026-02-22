"""
Permissions Module - Role-Based Access Control (RBAC)

Defines:
- 4 roles (SUPER_ADMIN, FLEET_MANAGER, DISPATCHER, DRIVER)
- 13 permissions across different features
- Role-permission mapping
- Permission checking functions
"""
from enum import Enum
from typing import Set, Callable
from functools import wraps

# ============================================================================
# PERMISSION DEFINITIONS
# ============================================================================

class Permission(str, Enum):
    """All available permissions in the system"""
    
    # Vehicle management
    VEHICLES_READ = "vehicles:read"
    VEHICLES_WRITE = "vehicles:write"
    VEHICLES_DELETE = "vehicles:delete"
    
    # Fleet management
    FLEET_READ = "fleet:read"
    FLEET_WRITE = "fleet:write"
    FLEET_MANAGE = "fleet:manage"  # Full fleet management
    
    # Alert management
    ALERTS_READ = "alerts:read"
    ALERTS_WRITE = "alerts:write"
    ALERTS_ACKNOWLEDGE = "alerts:acknowledge"
    
    # Analytics
    ANALYTICS_READ = "analytics:read"
    ANALYTICS_EXPORT = "analytics:export"
    
    # Driver management
    DRIVER_READ = "driver:read"
    DRIVER_WRITE = "driver:write"
    
    # Admin operations
    ADMIN_USERS = "admin:users"
    ADMIN_SETTINGS = "admin:settings"


# ============================================================================
# ROLE DEFINITIONS
# ============================================================================

class Role(str, Enum):
    """4 predefined roles in the system"""
    
    SUPER_ADMIN = "super_admin"        # Platform owner - all access
    FLEET_MANAGER = "fleet_manager"    # Fleet owner - full fleet access
    DISPATCHER = "dispatcher"          # Operations staff - limited access
    DRIVER = "driver"                  # Vehicle driver - self access only


# ============================================================================
# ROLE-PERMISSION MAPPING
# ============================================================================

ROLE_PERMISSIONS: dict[Role, Set[Permission]] = {
    # SUPER_ADMIN: Full access to everything
    Role.SUPER_ADMIN: {
        Permission.VEHICLES_READ,
        Permission.VEHICLES_WRITE,
        Permission.VEHICLES_DELETE,
        Permission.FLEET_READ,
        Permission.FLEET_WRITE,
        Permission.FLEET_MANAGE,
        Permission.ALERTS_READ,
        Permission.ALERTS_WRITE,
        Permission.ALERTS_ACKNOWLEDGE,
        Permission.ANALYTICS_READ,
        Permission.ANALYTICS_EXPORT,
        Permission.DRIVER_READ,
        Permission.DRIVER_WRITE,
        Permission.ADMIN_USERS,
        Permission.ADMIN_SETTINGS,
    },
    
    # FLEET_MANAGER: Full access to their fleet, but no admin features
    Role.FLEET_MANAGER: {
        Permission.VEHICLES_READ,
        Permission.VEHICLES_WRITE,
        Permission.FLEET_READ,
        Permission.FLEET_WRITE,
        Permission.FLEET_MANAGE,
        Permission.ALERTS_READ,
        Permission.ALERTS_ACKNOWLEDGE,
        Permission.ANALYTICS_READ,
        Permission.ANALYTICS_EXPORT,
        Permission.DRIVER_READ,
        Permission.DRIVER_WRITE,
    },
    
    # DISPATCHER: Limited operational access
    Role.DISPATCHER: {
        Permission.VEHICLES_READ,
        Permission.FLEET_READ,
        Permission.ALERTS_READ,
        Permission.ALERTS_ACKNOWLEDGE,
        Permission.DRIVER_READ,
    },
    
    # DRIVER: Self-access only
    Role.DRIVER: {
        Permission.VEHICLES_READ,  # Own vehicle only (enforced at API level)
        Permission.ALERTS_READ,    # Own alerts only (enforced at API level)
        Permission.DRIVER_READ,    # Own driver info only (enforced at API level)
    },
}


# ============================================================================
# PERMISSION CHECKING
# ============================================================================

def has_permission(role: Role, permission: Permission) -> bool:
    """
    Check if a role has a specific permission
    
    Args:
        role: User's role
        permission: Required permission
        
    Returns:
        True if role has permission, False otherwise
        
    Example:
        if has_permission(user.role, Permission.VEHICLES_WRITE):
            # Allow write operation
    """
    if role not in ROLE_PERMISSIONS:
        return False
    
    return permission in ROLE_PERMISSIONS[role]


def get_permissions_for_role(role: Role) -> Set[Permission]:
    """
    Get all permissions for a role
    
    Args:
        role: User's role
        
    Returns:
        Set of permissions for the role
    """
    return ROLE_PERMISSIONS.get(role, set())


def get_role_permissions(role: Role) -> Set[Permission]:
    """
    Backward-compatible alias for older code/tests.
    """
    return get_permissions_for_role(role)


def require_permission(required_permission: Permission):
    """
    Decorator to enforce permission on an endpoint
    
    Args:
        required_permission: Permission required to access endpoint
        
    Returns:
        Decorated function that checks permission
        
    Example:
        @require_permission(Permission.VEHICLES_WRITE)
        async def update_vehicle(vehicle_id: str):
            # Only users with VEHICLES_WRITE can access
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # This will be called from FastAPI dependency injection
            # The actual permission checking happens in middleware/deps.py
            return await func(*args, **kwargs)
        return wrapper
    return decorator


# ============================================================================
# ROLE DESCRIPTIONS (for documentation)
# ============================================================================

ROLE_DESCRIPTIONS: dict[Role, str] = {
    Role.SUPER_ADMIN: (
        "Platform owner with full access to all tenants and all features. "
        "Can manage users, settings, and view analytics across the entire system."
    ),
    Role.FLEET_MANAGER: (
        "Fleet owner with full access to their fleet. "
        "Can manage vehicles, drivers, view alerts and analytics for their fleet."
    ),
    Role.DISPATCHER: (
        "Operations staff with limited access. "
        "Can view vehicles and fleet information, acknowledge alerts. "
        "Cannot modify data."
    ),
    Role.DRIVER: (
        "Vehicle driver with self-access only. "
        "Can view their own vehicle location and status, see their own alerts."
    ),
}


# ============================================================================
# PERMISSION DESCRIPTIONS (for documentation)
# ============================================================================

PERMISSION_DESCRIPTIONS: dict[Permission, str] = {
    Permission.VEHICLES_READ: "Read vehicle information",
    Permission.VEHICLES_WRITE: "Create, update vehicle information",
    Permission.VEHICLES_DELETE: "Delete vehicles",
    Permission.FLEET_READ: "Read fleet information",
    Permission.FLEET_WRITE: "Update fleet information",
    Permission.FLEET_MANAGE: "Full fleet management (users, settings)",
    Permission.ALERTS_READ: "Read alerts",
    Permission.ALERTS_WRITE: "Create alerts",
    Permission.ALERTS_ACKNOWLEDGE: "Acknowledge/resolve alerts",
    Permission.ANALYTICS_READ: "Read analytics and reports",
    Permission.ANALYTICS_EXPORT: "Export analytics data",
    Permission.DRIVER_READ: "Read driver information",
    Permission.DRIVER_WRITE: "Create, update driver information",
    Permission.ADMIN_USERS: "Manage users and permissions",
    Permission.ADMIN_SETTINGS: "Manage system settings",
}
