"""
Security Module - JWT & Password Hashing

Handles:
- Password hashing using bcrypt
- JWT token generation and validation
- Token expiration and refresh logic
"""
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
import jwt
from passlib.context import CryptContext
from pydantic import ValidationError

from app.config import settings

# Password hashing context (bcrypt)
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


# ============================================================================
# PASSWORD HASHING
# ============================================================================

def hash_password(password: str) -> str:
    """
    Hash a password using bcrypt
    
    Args:
        password: Plain text password
        
    Returns:
        Hashed password string
    """
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify a plain text password against a hashed password
    
    Args:
        plain_password: Plain text password to check
        hashed_password: Hashed password to check against
        
    Returns:
        True if password matches, False otherwise
    """
    return pwd_context.verify(plain_password, hashed_password)


# ============================================================================
# JWT TOKEN HANDLING
# ============================================================================

def create_access_token(
    data: Dict[str, Any],
    expires_delta: Optional[timedelta] = None
) -> str:
    """
    Create a JWT access token
    
    Args:
        data: Dictionary of claims to include in token (e.g., {'sub': user_id})
        expires_delta: Optional custom expiration time
        
    Returns:
        Encoded JWT token
        
    Example:
        token = create_access_token({
            'sub': 'user_123',
            'tenant_id': 'fleet_delhi_jaipur',
            'role': 'fleet_manager'
        })
    """
    to_encode = data.copy()
    
    # Set expiration time
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(
            minutes=settings.access_token_expire_minutes
        )
    
    to_encode.update({"exp": expire})
    
    # Encode and return JWT
    encoded_jwt = jwt.encode(
        to_encode,
        settings.secret_key,
        algorithm=settings.algorithm
    )
    return encoded_jwt


def create_refresh_token(data: Dict[str, Any]) -> str:
    """
    Create a JWT refresh token (longer expiration)
    
    Args:
        data: Dictionary of claims to include in token
        
    Returns:
        Encoded JWT refresh token
    """
    to_encode = data.copy()
    
    # Refresh tokens expire in 7 days
    expire = datetime.utcnow() + timedelta(
        days=settings.refresh_token_expire_days
    )
    
    to_encode.update({"exp": expire})
    
    encoded_jwt = jwt.encode(
        to_encode,
        settings.secret_key,
        algorithm=settings.algorithm
    )
    return encoded_jwt


def create_tokens(user_id: str, tenant_id: str, role: str) -> tuple[str, str]:
    """
    Backward-compatible helper returning access and refresh tokens.
    """
    token_data = {"sub": user_id, "tenant_id": tenant_id, "role": role}
    access_token = create_access_token(token_data)
    refresh_token = create_refresh_token(token_data)
    return access_token, refresh_token


def decode_token(token: str) -> Optional[Dict[str, Any]]:
    """
    Decode and validate a JWT token
    
    Args:
        token: JWT token to decode
        
    Returns:
        Dictionary of claims if valid, None if invalid
        
    Raises:
        jwt.ExpiredSignatureError: If token has expired
        jwt.InvalidTokenError: If token is invalid
    """
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.algorithm]
        )
        return payload
    except jwt.ExpiredSignatureError:
        raise
    except jwt.InvalidTokenError:
        raise


def verify_token(token: str) -> Dict[str, Any]:
    """
    Verify token is valid and not expired
    
    Args:
        token: JWT token to verify
        
    Returns:
        Token payload
        
    Raises:
        ValueError: If token is invalid or expired
    """
    try:
        payload = decode_token(token)
        if payload is None:
            raise ValueError("Invalid token")
        return payload
    except jwt.ExpiredSignatureError:
        raise ValueError("Token has expired")
    except jwt.InvalidTokenError as e:
        raise ValueError(f"Invalid token: {str(e)}")


def extract_token_from_header(authorization_header: str) -> Optional[str]:
    """
    Extract JWT token from Authorization header
    
    Args:
        authorization_header: Authorization header value (e.g., "Bearer <token>")
        
    Returns:
        Token string if valid format, None otherwise
        
    Example:
        token = extract_token_from_header("Bearer eyJhbGc...")
    """
    if not authorization_header:
        return None
    
    parts = authorization_header.split()
    
    # Check format: "Bearer <token>"
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    
    return parts[1]
