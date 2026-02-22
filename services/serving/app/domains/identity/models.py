"""
Identity Domain - Models

Contains all Pydantic models for:
- Authentication (login, registration)
- User management
- JWT tokens
- RBAC (Role-Based Access Control)
"""
from pydantic import BaseModel, Field, EmailStr
from datetime import datetime
from uuid import UUID
from typing import Optional


class LoginRequest(BaseModel):
    """Login request payload"""
    email: EmailStr = Field(..., description="User email address")
    password: str = Field(..., min_length=1, description="User password")
    
    class Config:
        json_schema_extra = {
            "example": {
                "email": "manager@fleet.com",
                "password": "SecurePass123!"
            }
        }


class LoginResponse(BaseModel):
    """Login response with JWT tokens"""
    access_token: str = Field(..., description="JWT access token")
    refresh_token: str = Field(..., description="JWT refresh token")
    token_type: str = Field("bearer", description="Token type")
    expires_in: int = Field(..., description="Access token expiration in seconds")
    user: "UserResponse" = Field(..., description="User information")


class RefreshTokenRequest(BaseModel):
    """Refresh token request"""
    refresh_token: str = Field(..., description="Refresh token")


class RegisterRequest(BaseModel):
    """User registration request"""
    email: EmailStr = Field(..., description="User email address")
    password: str = Field(..., min_length=8, description="User password (min 8 characters)")
    full_name: str = Field(..., min_length=1, max_length=255, description="Full name")
    tenant_id: UUID = Field(..., description="Fleet ID (tenant identifier)")
    role: str = Field(..., description="User role: super_admin, fleet_manager, dispatcher, driver")
    
    class Config:
        json_schema_extra = {
            "example": {
                "email": "manager@fleet.com",
                "password": "SecurePass123!",
                "full_name": "John Manager",
                "tenant_id": "550e8400-e29b-41d4-a716-446655440000",
                "role": "fleet_manager"
            }
        }


class UserResponse(BaseModel):
    """User information response"""
    user_id: UUID = Field(..., description="User ID")
    email: str = Field(..., description="Email address")
    full_name: str = Field(..., description="Full name")
    tenant_id: UUID = Field(..., description="Fleet ID (tenant)")
    role: str = Field(..., description="User role")
    is_active: bool = Field(..., description="Whether user is active")
    created_at: datetime = Field(..., description="Account creation timestamp")
    
    class Config:
        from_attributes = True


class ChangePasswordRequest(BaseModel):
    """Change password request"""
    old_password: str = Field(..., description="Current password")
    new_password: str = Field(..., min_length=8, description="New password (min 8 characters)")


class TokenPayload(BaseModel):
    """JWT token payload"""
    sub: UUID = Field(..., description="Subject (user_id)")
    tenant_id: UUID = Field(..., description="Tenant ID for multi-tenancy")
    role: str = Field(..., description="User role")
    exp: int = Field(..., description="Expiration timestamp")
    iat: int = Field(..., description="Issued at timestamp")

