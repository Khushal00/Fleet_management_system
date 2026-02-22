"""
Authentication Endpoints

Handles user registration, login, token refresh, and logout.
"""
from fastapi import APIRouter, HTTPException, status, Depends
from uuid import UUID

from app.api.deps import get_user, get_user_id, get_request_context, RequestContext
from app.domains.identity.service import IdentityService
from app.domains.identity.repository import UserRepository
from app.api.deps import get_db_connection, get_redis_client
from app.core.security import hash_password
from app.models.auth import LoginRequest, RegisterRequest
from app.domains.identity.models import LoginResponse as DomainLoginResponse, UserResponse as DomainUserResponse

router = APIRouter()


# Initialize services (in production, use dependency injection)
async def get_identity_service(
    db=Depends(get_db_connection),
    redis_client=Depends(get_redis_client),
) -> IdentityService:
    """Get identity service instance with DB connection + Redis injected by FastAPI."""
    user_repo = UserRepository(db, redis_client)
    return IdentityService(user_repo=user_repo, redis=redis_client)


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(
    request: RegisterRequest,
    service: IdentityService = Depends(get_identity_service)
):
    """
    Register a new user.
    
    **Required:**
    - email: User email (unique)
    - password: Strong password (min 8 chars)
    - full_name: User's full name
    - tenant_id: Fleet ID (user's organization)
    - role: User role (super_admin, fleet_manager, dispatcher, driver)
    
    **Returns:** Created user information (no tokens)
    """
    try:
        user = await service.register_user(
            data=request,
            fleet_id=request.tenant_id
        )
        return user
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Registration failed"
        )


@router.post("/login")
async def login(
    request: LoginRequest,
    service: IdentityService = Depends(get_identity_service)
):
    """
    Login user and return JWT tokens.
    
    **Required:**
    - email: User email
    - password: User password
    
    **Returns:**
    - access_token: JWT token (valid for 30 min)
    - refresh_token: Refresh token (valid for 7 days)
    - token_type: Always "bearer"
    - expires_in: Token expiration in seconds
    - user: User information
    """
    try:
        response = await service.login(
            email=request.email,
            password=request.password
        )
        return response
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Login failed"
        )


@router.post("/refresh")
async def refresh_token(
    request: dict,
    service: IdentityService = Depends(get_identity_service)
):
    """
    Refresh access token using refresh token.
    
    **Required:**
    - refresh_token: Valid refresh token
    
    **Returns:**
    - access_token: New JWT token (valid for 30 min)
    - refresh_token: Same refresh token
    - token_type: Always "bearer"
    - expires_in: Token expiration in seconds
    """
    try:
        refresh_token_str = request.get("refresh_token")
        if not refresh_token_str:
            raise ValueError("refresh_token required")
        
        response = await service.refresh_token(refresh_token_str)
        return response
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Token refresh failed"
        )


@router.post("/logout", status_code=status.HTTP_200_OK)
async def logout(
    request: dict,
    service: IdentityService = Depends(get_identity_service)
):
    """
    Logout user by revoking refresh token.
    
    **Required:**
    - refresh_token: Valid refresh token to revoke
    
    **Returns:**
    - message: Logout successful
    """
    try:
        refresh_token_str = request.get("refresh_token")
        if not refresh_token_str:
            raise ValueError("refresh_token required")
        
        success = await service.logout(refresh_token_str)
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Logout failed"
            )
        
        return {"message": "Logout successful"}
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Logout failed"
        )


@router.get("/me", response_model=DomainUserResponse)
async def get_current_user(
    context: RequestContext = Depends(RequestContext)
):
    """
    Get current authenticated user information.
    
    **Returns:** Current user details
    """
    from datetime import datetime

    return DomainUserResponse(
        user_id=context.user_id,
        email=context.user.get("email", ""),
        full_name=context.user.get("full_name", ""),
        tenant_id=context.tenant_id,
        role=context.role,
        is_active=context.user.get("is_active", True),
        created_at=datetime.utcnow()
    )


@router.get("/verify", status_code=status.HTTP_200_OK)
async def verify_token(
    user: dict = Depends(get_user)
):
    """
    Verify that the provided token is valid.
    
    **Returns:**
    - valid: True if token is valid
    - user_id: User ID from token
    - role: User role from token
    """
    return {
        "valid": True,
        "user_id": user.get("sub"),
        "role": user.get("role"),
        "tenant_id": user.get("tenant_id")
    }
