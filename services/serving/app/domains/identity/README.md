# Identity Bounded Context

## Overview
The Identity context is responsible for user authentication, authorization, JWT token management, and Role-Based Access Control (RBAC).

## Current Implementation ✅

### Phase 1 & 2 (Complete)
- ✅ **Models** (`models.py`)
  - LoginRequest, LoginResponse (authentication)
  - RegisterRequest, UserResponse (user management)
  - RefreshTokenRequest, TokenPayload (JWT tokens)
  - ChangePasswordRequest (password management)

- ✅ **Repository** (`repository.py`)
  - UserRepository: User CRUD operations
  - Password hashing and verification (bcrypt)
  - User authentication
  - RBAC permission checking
  - JWT refresh token management

## To Implement 📝

### Phase 3: Service Layer
Create `service.py` with business logic:

```python
class AuthService:
    """Authentication and authorization business logic"""
    
    async def login(
        self,
        email: str,
        password: str
    ) -> LoginResponse:
        """
        Authenticate user and generate JWT tokens
        
        Business logic:
        - Authenticate user (email + password)
        - Generate access token (15 min expiry)
        - Generate refresh token (7 days expiry)
        - Store refresh token in DB
        - Publish 'UserLoggedIn' event
        - Return tokens + user info
        """
        pass
    
    async def refresh_access_token(
        self,
        refresh_token: str
    ) -> LoginResponse:
        """
        Refresh access token using refresh token
        
        Business logic:
        - Verify refresh token
        - Check if token is revoked
        - Generate new access token
        - Return new tokens
        """
        pass
    
    async def logout(
        self,
        refresh_token: str
    ) -> bool:
        """
        Logout user (revoke refresh token)
        
        Business logic:
        - Revoke refresh token
        - Publish 'UserLoggedOut' event
        - Return success
        """
        pass
    
    async def register_user(
        self,
        data: RegisterRequest,
        created_by: UUID
    ) -> UserResponse:
        """
        Register a new user
        
        Business logic:
        - Check if email already exists
        - Validate role permissions (only fleet_manager can create users)
        - Hash password
        - Create user
        - Publish 'UserCreated' event
        - Send welcome email (Phase 5)
        - Return user info
        """
        pass
```

### Phase 4: API Endpoints
Create API routes in `services/serving/app/api/v1/endpoints/auth.py`:

```python
@router.post("/api/v1/auth/login", response_model=LoginResponse)
async def login(data: LoginRequest):
    """Login with email and password"""
    pass

@router.post("/api/v1/auth/refresh", response_model=LoginResponse)
async def refresh_token(data: RefreshTokenRequest):
    """Refresh access token"""
    pass

@router.post("/api/v1/auth/logout")
async def logout(refresh_token: str):
    """Logout (revoke refresh token)"""
    pass

@router.post("/api/v1/auth/register", response_model=UserResponse)
async def register(data: RegisterRequest):
    """Register a new user"""
    pass

@router.get("/api/v1/users/me", response_model=UserResponse)
async def get_current_user(current_user: UserResponse = Depends(get_current_user)):
    """Get current user info"""
    pass

@router.post("/api/v1/users/me/change-password")
async def change_password(
    data: ChangePasswordRequest,
    current_user: UserResponse = Depends(get_current_user)
):
    """Change password"""
    pass

@router.get("/api/v1/users", response_model=PaginatedResponse)
async def get_users(
    fleet_id: UUID,
    current_user: UserResponse = Depends(require_permission("user:read"))
):
    """Get all users for a fleet (requires permission)"""
    pass
```

### Phase 5: Real-time Features
- Email verification
- Password reset via email
- Two-factor authentication (2FA)
- Session management
- Login history tracking

### Phase 6: Advanced Features
- OAuth2 integration (Google, Microsoft)
- Single Sign-On (SSO)
- API key management
- Fine-grained permissions (resource-level)
- Audit logging for security events

## RBAC Roles

### Role Hierarchy:
1. **SUPER_ADMIN** - Platform owner
   - Permissions: `["*"]` (all permissions)
   - Can manage all fleets

2. **FLEET_MANAGER** - Company owner
   - Permissions: Full access to their fleet
   - Can manage vehicles, drivers, users, assignments

3. **DISPATCHER** - Operations staff
   - Permissions: Read vehicles/drivers, manage assignments
   - Cannot manage users or fleet settings

4. **DRIVER** - Vehicle driver
   - Permissions: Read own vehicle, telemetry, alerts
   - Cannot access other drivers' data

### Permission Format:
- `resource:action` (e.g., `vehicle:read`, `driver:write`)
- `resource:action:scope` (e.g., `vehicle:read:own`)
- Wildcard: `vehicle:*` (all actions on vehicles)

## Domain Boundaries

### This Context Owns:
- User data (users table)
- Authentication (login, password verification)
- Authorization (RBAC, permissions)
- JWT token management (refresh_tokens table)
- Password hashing

### This Context Does NOT Own:
- ❌ Driver data (belongs to Dispatch context)
- ❌ Fleet data (belongs to Fleet context)
- ❌ Email sending (belongs to Notification service in Phase 5)

### Cross-Context Communication:
When implementing Phase 3+, use service layer for cross-context communication:

```python
# Example: Create driver with user account
class DispatchService:
    def __init__(self, driver_repo, auth_service):
        self.driver_repo = driver_repo
        self.auth_service = auth_service  # Cross-context dependency
    
    async def create_driver_with_account(self, driver_data, user_data):
        # Create driver in Dispatch context
        driver = await self.driver_repo.create_driver(driver_data)
        
        # Cross-context call to Identity to create user account
        user = await self.auth_service.register_user(user_data)
        
        return {"driver": driver, "user": user}
```

## Notes
- JWT access tokens expire in 15 minutes
- JWT refresh tokens expire in 7 days
- Passwords are hashed using bcrypt (72-byte limit)
- All API endpoints (except login/register) require authentication
- Multi-tenancy enforced via `tenant_id` in JWT payload
- Refresh tokens stored in database for revocation support

