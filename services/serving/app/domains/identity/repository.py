"""
Identity Domain - Repository

Contains all data access operations for:
- User authentication (login, password verification)
- User management (CRUD)
- Role-Based Access Control (RBAC)
- JWT refresh token management
"""
from typing import Optional, List, Dict
from uuid import UUID
from datetime import datetime, timedelta
from passlib.context import CryptContext
import hashlib

from app.repositories.base import BaseRepository
from app.domains.identity.models import UserResponse, RegisterRequest
from app.models.common import PaginationParams, PaginatedResponse


# Password hashing context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class UserRepository(BaseRepository):
    """Repository for user operations"""
    
    def __init__(self, db, redis=None):
        """
        Initialize user repository
        
        Args:
            db: Database connection
            redis: Redis client (optional, for caching permissions)
        """
        super().__init__(db)
        self.redis = redis
    
    def hash_password(self, password: str) -> str:
        """
        Hash a password using bcrypt

        Note: Bcrypt has a 72-byte limit, so we truncate if necessary
        """
        # Bcrypt has a 72-byte limit
        password_bytes = password.encode('utf-8')[:72]
        return pwd_context.hash(password_bytes.decode('utf-8'))

    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """
        Verify a password against its hash

        Note: Bcrypt has a 72-byte limit, so we truncate if necessary
        """
        # Bcrypt has a 72-byte limit
        password_bytes = plain_password.encode('utf-8')[:72]
        return pwd_context.verify(password_bytes.decode('utf-8'), hashed_password)
    
    async def get_user_by_email(self, email: str) -> Optional[UserResponse]:
        """
        Get user by email address
        
        Args:
            email: User email
            
        Returns:
            User information or None if not found
        """
        query = """
            SELECT user_id, email, full_name, tenant_id, role, is_active, created_at
            FROM users
            WHERE email = $1
        """
        row = await self._fetchrow(query, email)
        
        if not row:
            return None
        
        return UserResponse(**self._record_to_dict(row))
    
    async def get_user_by_id(self, user_id: UUID) -> Optional[UserResponse]:
        """
        Get user by ID
        
        Args:
            user_id: User ID
            
        Returns:
            User information or None if not found
        """
        query = """
            SELECT user_id, email, full_name, tenant_id, role, is_active, created_at
            FROM users
            WHERE user_id = $1
        """
        row = await self._fetchrow(query, user_id)
        
        if not row:
            return None
        
        return UserResponse(**self._record_to_dict(row))
    
    async def create_user(self, data: RegisterRequest) -> UserResponse:
        """
        Create a new user
        
        Args:
            data: User registration data
            
        Returns:
            Created user information
        """
        # Hash the password
        hashed_password = self.hash_password(data.password)
        
        query = """
            INSERT INTO users (email, password_hash, full_name, tenant_id, role)
            VALUES ($1, $2, $3, $4, $5)
            RETURNING user_id, email, full_name, tenant_id, role, is_active, created_at
        """
        row = await self._fetchrow(
            query,
            data.email,
            hashed_password,
            data.full_name,
            data.tenant_id,
            data.role
        )
        
        return UserResponse(**self._record_to_dict(row))
    
    async def authenticate_user(self, email: str, password: str) -> Optional[UserResponse]:
        """
        Authenticate user with email and password
        
        Args:
            email: User email
            password: Plain text password
            
        Returns:
            User information if authentication successful, None otherwise
        """
        query = """
            SELECT user_id, email, password_hash, full_name, tenant_id, role, is_active, created_at
            FROM users
            WHERE email = $1 AND is_active = true
        """
        row = await self._fetchrow(query, email)
        
        if not row:
            return None
        
        user_dict = self._record_to_dict(row)
        
        # Verify password
        if not self.verify_password(password, user_dict['password_hash']):
            return None
        
        # Remove password_hash from response
        del user_dict['password_hash']

        return UserResponse(**user_dict)

    async def get_users_by_fleet(self, fleet_id: UUID, pagination: PaginationParams) -> PaginatedResponse:
        """
        Get all users for a fleet with pagination

        Args:
            fleet_id: Fleet ID (tenant_id)
            pagination: Pagination parameters

        Returns:
            Paginated list of users
        """
        query = """
            SELECT user_id, email, full_name, tenant_id, role, is_active, created_at
            FROM users
            WHERE tenant_id = $1
            ORDER BY created_at DESC
        """

        count_query = "SELECT COUNT(*) FROM users WHERE tenant_id = $1"

        return await self.paginate(query, count_query, [fleet_id], pagination)

    async def get_user_permissions(self, user_id: UUID) -> List[str]:
        """
        Get user permissions based on role (RBAC)

        Args:
            user_id: User ID

        Returns:
            List of permission strings
        """
        user = await self.get_user_by_id(user_id)

        if not user:
            return []

        # Define permissions by role
        role_permissions = {
            "super_admin": ["*"],  # All permissions
            "fleet_manager": [
                "fleet:read", "fleet:write",
                "vehicle:read", "vehicle:write",
                "driver:read", "driver:write",
                "user:read", "user:write",
                "assignment:read", "assignment:write",
                "alert:read", "alert:write",
                "telemetry:read",
                "analytics:read"
            ],
            "dispatcher": [
                "vehicle:read",
                "driver:read",
                "assignment:read", "assignment:write",
                "alert:read",
                "telemetry:read"
            ],
            "driver": [
                "vehicle:read:own",
                "telemetry:read:own",
                "alert:read:own"
            ]
        }

        return role_permissions.get(user.role, [])

    async def check_permission(self, user_id: UUID, permission: str) -> bool:
        """
        Check if user has a specific permission

        Args:
            user_id: User ID
            permission: Permission string (e.g., "vehicle:read")

        Returns:
            True if user has permission, False otherwise
        """
        permissions = await self.get_user_permissions(user_id)

        # Super admin has all permissions
        if "*" in permissions:
            return True

        # Check exact match
        if permission in permissions:
            return True

        # Check wildcard match (e.g., "vehicle:*" matches "vehicle:read")
        parts = permission.split(":")
        if len(parts) >= 2:
            wildcard = f"{parts[0]}:*"
            if wildcard in permissions:
                return True

        return False

    async def create_refresh_token(
        self,
        user_id: UUID,
        token: str,
        expires_at: datetime
    ) -> None:
        """
        Store refresh token in database

        Args:
            user_id: User ID
            token: Refresh token string
            expires_at: Token expiration datetime
        """
        # Store a hash of the token for security
        token_hash = hashlib.sha256(token.encode('utf-8')).hexdigest()
        query = """
            INSERT INTO refresh_tokens (user_id, token_hash, expires_at)
            VALUES ($1, $2, $3)
        """
        await self._execute(query, user_id, token_hash, expires_at)

    async def verify_refresh_token(self, token: str) -> Optional[UUID]:
        """
        Verify refresh token and return user_id if valid

        Args:
            token: Refresh token string

        Returns:
            User ID if token is valid and not expired, None otherwise
        """
        # Verify by comparing token hash
        token_hash = hashlib.sha256(token.encode('utf-8')).hexdigest()
        query = """
            SELECT user_id, expires_at
            FROM refresh_tokens
            WHERE token_hash = $1
        """
        row = await self._fetchrow(query, token_hash)

        if not row:
            return None

        # Check if token is expired
        if row['expires_at'] < datetime.utcnow():
            return None

        return row['user_id']

    async def revoke_refresh_token(self, token: str) -> bool:
        """
        Revoke a refresh token (logout)

        Args:
            token: Refresh token string

        Returns:
            True if token was revoked, False if not found
        """
        # Delete the refresh token by its hash
        token_hash = hashlib.sha256(token.encode('utf-8')).hexdigest()
        query = """
            DELETE FROM refresh_tokens
            WHERE token_hash = $1
            RETURNING token_id
        """
        row = await self._fetchrow(query, token_hash)

        return row is not None

    async def revoke_all_user_tokens(self, user_id: UUID) -> int:
        """
        Revoke all refresh tokens for a user (logout from all devices)

        Args:
            user_id: User ID

        Returns:
            Number of tokens revoked
        """
        # Delete all refresh tokens for the user
        query = """
            DELETE FROM refresh_tokens
            WHERE user_id = $1
        """
        result = await self._execute(query, user_id)

        # _execute returns a string like 'DELETE <n>' or similar; attempt to parse
        try:
            return int(result.split()[-1]) if result else 0
        except Exception:
            return 0

    async def update_password(self, user_id: UUID, new_password: str) -> bool:
        """
        Update user password

        Args:
            user_id: User ID
            new_password: New plain text password

        Returns:
            True if password was updated, False if user not found
        """
        hashed_password = self.hash_password(new_password)

        query = """
            UPDATE users
            SET password_hash = $1
            WHERE user_id = $2
            RETURNING user_id
        """
        row = await self._fetchrow(query, hashed_password, user_id)

        return row is not None

