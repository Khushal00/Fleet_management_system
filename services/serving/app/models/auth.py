"""
Authentication Models - Pydantic schemas for API
"""
from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from datetime import datetime
from uuid import UUID


class LoginRequest(BaseModel):
    """User login request"""
    email: EmailStr = Field(..., description="User email address")
    password: str = Field(..., min_length=8, description="User password")


class RegisterRequest(BaseModel):
    """User registration request"""
    email: EmailStr = Field(..., description="User email address")
    password: str = Field(..., min_length=8, description="User password")
    full_name: str = Field(..., min_length=2, description="User full name")
    tenant_id: Optional[UUID] = Field(None, description="Tenant/Fleet ID")
    role: str = Field(default="driver", description="User role")


class LoginResponse(BaseModel):
    """User login response with tokens"""
    access_token: str = Field(..., description="JWT access token")
    refresh_token: str = Field(..., description="JWT refresh token")
    token_type: str = Field(default="bearer")
    expires_in: int = Field(default=1800, description="Access token TTL in seconds")


class UserResponse(BaseModel):
    """User profile response"""
    id: UUID = Field(..., description="User ID")
    email: EmailStr = Field(..., description="User email")
    full_name: str = Field(..., description="User full name")
    role: str = Field(..., description="User role (SUPER_ADMIN, FLEET_MANAGER, DISPATCHER, DRIVER)")
    tenant_id: UUID = Field(..., description="User's tenant ID")
    is_active: bool = Field(default=True)
    created_at: datetime = Field(..., description="User creation timestamp")
    updated_at: datetime = Field(..., description="User last update timestamp")

    class Config:
        from_attributes = True


class TokenRefreshRequest(BaseModel):
    """Token refresh request"""
    refresh_token: str = Field(..., description="Refresh token")


class TokenVerifyRequest(BaseModel):
    """Token verification request"""
    token: str = Field(..., description="Token to verify")
