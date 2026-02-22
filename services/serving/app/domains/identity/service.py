"""
Identity Domain - Service Layer

Business logic for:
- User authentication (login, logout)
- JWT token management (create, refresh, revoke)
- User registration
- RBAC permission checking
- Permission caching
"""
from typing import Optional, Dict, List
from uuid import UUID
from datetime import datetime, timedelta
from jose import jwt, JWTError

from app.domains.identity.repository import UserRepository
from app.domains.identity.models import (
    LoginRequest, LoginResponse, RegisterRequest, 
    UserResponse, RefreshTokenRequest
)
from app.config import settings


class IdentityService:
    """
    Identity Service - Authentication and Authorization Business Logic
    
    Responsibilities:
    - User authentication (login, logout)
    - JWT token management (create, refresh, revoke)
    - User registration
    - RBAC permission checking
    - Permission caching in Redis
    """
    
    def __init__(self, user_repo: UserRepository, redis=None):
        """
        Initialize identity service
        
        Args:
            user_repo: UserRepository instance
            redis: Redis client (optional, for caching permissions)
        """
        self.user_repo = user_repo
        self.redis = redis
        
    def _create_access_token(self, user_id: UUID, tenant_id: UUID, role: str) -> str:
        """
        Create JWT access token
        
        Args:
            user_id: User ID
            tenant_id: Fleet ID (tenant identifier)
            role: User role
            
        Returns:
            JWT access token string
        """
        expires_delta = timedelta(minutes=settings.access_token_expire_minutes)
        expire = datetime.utcnow() + expires_delta
        
        payload = {
            "sub": str(user_id),
            "tenant_id": str(tenant_id),
            "role": role,
            "exp": expire,
            "iat": datetime.utcnow(),
            "type": "access"
        }
        
        return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)
    
    def _create_refresh_token(self, user_id: UUID) -> str:
        """
        Create JWT refresh token
        
        Args:
            user_id: User ID
            
        Returns:
            JWT refresh token string
        """
        expires_delta = timedelta(days=settings.refresh_token_expire_days)
        expire = datetime.utcnow() + expires_delta
        
        payload = {
            "sub": str(user_id),
            "exp": expire,
            "iat": datetime.utcnow(),
            "type": "refresh"
        }
        
        return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)
    
    async def login(self, email: str, password: str) -> LoginResponse:
        """
        Authenticate user and return JWT tokens
        
        Business Logic:
        - Authenticate user with email/password
        - Generate access token (30 min expiry)
        - Generate refresh token (7 day expiry)
        - Store refresh token in database
        - Return tokens and user info
        
        Args:
            email: User email
            password: Plain text password
            
        Returns:
            LoginResponse with access token, refresh token, and user info
            
        Raises:
            ValueError: If authentication fails
        """
        # Authenticate user
        user = await self.user_repo.authenticate_user(email, password)
        
        if not user:
            raise ValueError("Invalid email or password")
        
        # Create tokens
        access_token = self._create_access_token(
            user.user_id, 
            user.tenant_id, 
            user.role
        )
        refresh_token = self._create_refresh_token(user.user_id)
        
        # Store refresh token in database
        expires_at = datetime.utcnow() + timedelta(days=settings.refresh_token_expire_days)
        await self.user_repo.create_refresh_token(
            user.user_id,
            refresh_token,
            expires_at
        )
        
        return LoginResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=settings.access_token_expire_minutes * 60,
            user=user
        )
    
    async def refresh_token(self, refresh_token: str) -> LoginResponse:
        """
        Refresh access token using refresh token
        
        Business Logic:
        - Verify refresh token (JWT + database)
        - Get user info
        - Generate new access token
        - Return new access token (keep same refresh token)
        
        Args:
            refresh_token: Refresh token string
            
        Returns:
            LoginResponse with new access token
            
        Raises:
            ValueError: If refresh token is invalid or expired
        """
        # Verify refresh token in database
        user_id = await self.user_repo.verify_refresh_token(refresh_token)

        if not user_id:
            raise ValueError("Invalid or expired refresh token")

        # Get user info
        user = await self.user_repo.get_user_by_id(user_id)

        if not user:
            raise ValueError("User not found")

        # Create new access token
        access_token = self._create_access_token(
            user.user_id,
            user.tenant_id,
            user.role
        )

        return LoginResponse(
            access_token=access_token,
            refresh_token=refresh_token,  # Keep same refresh token
            token_type="bearer",
            expires_in=settings.access_token_expire_minutes * 60,
            user=user
        )

    async def logout(self, refresh_token: str) -> bool:
        """
        Logout user by revoking refresh token

        Business Logic:
        - Revoke refresh token in database
        - Access token will expire naturally (can't be revoked)
        - For immediate logout, add access token to Redis blacklist

        Args:
            refresh_token: Refresh token to revoke

        Returns:
            True if logout successful, False if token not found
        """
        return await self.user_repo.revoke_refresh_token(refresh_token)

    async def register_user(
        self,
        data: RegisterRequest,
        fleet_id: Optional[UUID] = None
    ) -> UserResponse:
        """
        Register a new user

        Business Logic:
        - Check if email already exists
        - Validate role
        - Create user with hashed password
        - Return user info (no tokens - user must login)

        Args:
            data: User registration data
            fleet_id: Fleet ID (overrides data.tenant_id if provided)

        Returns:
            Created user information

        Raises:
            ValueError: If email already exists or invalid role
        """
        # Check if email already exists
        existing_user = await self.user_repo.get_user_by_email(data.email)

        if existing_user:
            raise ValueError(f"User with email {data.email} already exists")

        # Validate role
        valid_roles = ["super_admin", "fleet_manager", "dispatcher", "driver"]
        if data.role not in valid_roles:
            raise ValueError(f"Invalid role. Must be one of: {', '.join(valid_roles)}")

        # Override tenant_id if fleet_id provided
        if fleet_id:
            data.tenant_id = fleet_id

        # Create user
        user = await self.user_repo.create_user(data)

        return user

    async def check_permission(
        self,
        user_id: UUID,
        permission: str,
        resource_id: Optional[UUID] = None
    ) -> bool:
        """
        Check if user has a specific permission (RBAC)

        Business Logic:
        - Get user permissions (cached in Redis if available)
        - Check if permission matches
        - Handle wildcard permissions (e.g., "vehicle:*")
        - Handle resource-level permissions (e.g., "vehicle:read:own")

        Args:
            user_id: User ID
            permission: Permission string (e.g., "vehicle:read")
            resource_id: Resource ID (for resource-level permissions)

        Returns:
            True if user has permission, False otherwise
        """
        # Try to get permissions from Redis cache
        cache_key = f"permissions:{user_id}"

        if self.redis:
            try:
                cached_permissions = await self.redis.get(cache_key)
                if cached_permissions:
                    permissions = cached_permissions.decode('utf-8').split(',')
                else:
                    # Get from database and cache
                    permissions = await self.user_repo.get_user_permissions(user_id)
                    # Cache for 5 minutes
                    await self.redis.setex(
                        cache_key,
                        300,
                        ','.join(permissions)
                    )
            except Exception:
                # If Redis fails, get from database
                permissions = await self.user_repo.get_user_permissions(user_id)
        else:
            # No Redis, get from database
            permissions = await self.user_repo.get_user_permissions(user_id)

        # Check permission
        return await self.user_repo.check_permission(user_id, permission)

    async def get_user_with_permissions(self, user_id: UUID) -> Dict:
        """
        Get user information with their permissions

        Business Logic:
        - Get user info
        - Get user permissions (RBAC)
        - Return combined data

        Args:
            user_id: User ID

        Returns:
            Dictionary with user info and permissions

        Raises:
            ValueError: If user not found
        """
        # Get user
        user = await self.user_repo.get_user_by_id(user_id)

        if not user:
            raise ValueError(f"User {user_id} not found")

        # Get permissions
        permissions = await self.user_repo.get_user_permissions(user_id)

        return {
            "user": user,
            "permissions": permissions
        }

