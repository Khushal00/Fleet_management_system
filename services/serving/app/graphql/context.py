"""
GraphQL context helpers.
"""
from typing import Any, Dict, Optional
from fastapi import Request

from app.core.security import extract_token_from_header, verify_token


async def get_context(request: Request) -> Dict[str, Any]:
    """
    Build context for GraphQL resolvers with optional authenticated user.
    """
    user: Optional[dict] = None
    auth_header = request.headers.get("Authorization")
    token = extract_token_from_header(auth_header)
    if token:
        try:
            user = verify_token(token)
        except Exception:
            user = None
    return {"request": request, "user": user}

