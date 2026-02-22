
# Phase 4 Quick Reference Guide

## For API Developers - How to Use Phase 4 Security

### 1. Protect an Endpoint with Authentication

**Simple - Any authenticated user:**
```python
from fastapi import APIRouter, Depends
from app.middleware.auth import get_current_user

router = APIRouter()

@router.get("/profile")
async def get_profile(current_user: dict = Depends(get_current_user)):
    user_id = current_user["sub"]  # UUID
    role = current_user["role"]     # "super_admin", "fleet_manager", etc
    tenant_id = current_user["tenant_id"]  # UUID of fleet
    
    return {"user_id": user_id, "role": role}
```

### 2. Require Specific Role

**One role:**
```python
from app.middleware.auth import require_role

@router.post("/vehicles")
async def create_vehicle(
    data: CreateVehicleRequest,
    current_user: dict = Depends(require_role("fleet_manager"))
):
    # Only fleet_manager can access this endpoint
    return {"status": "created"}
```

**Multiple roles (any one):**
```python
from app.middleware.auth import require_any_role

@router.patch("/alerts/{alert_id}")
async def acknowledge_alert(
    alert_id: UUID,
    current_user: dict = Depends(require_any_role("super_admin", "dispatcher"))
):
    # super_admin OR dispatcher can access
    return {"status": "acknowledged"}
```

### 3. Filter Data by Tenant

**Get current tenant and filter:**
```python
from app.middleware.tenant_isolation import get_tenant_id

@router.get("/vehicles")
async def list_vehicles(
    tenant_id: UUID = Depends(get_tenant_id)
):
    # Automatically get user's fleet_id
    vehicles = await vehicle_repo.get_by_fleet(tenant_id)
    return vehicles
```

### 4. Complete Example - Multi-layer Security

```python
from fastapi import APIRouter, Depends
from app.middleware.auth import require_role
from app.middleware.tenant_isolation import get_tenant_id

router = APIRouter()

@router.post("/vehicles")
async def create_vehicle(
    data: CreateVehicleRequest,
    current_user: dict = Depends(require_role("fleet_manager")),
    tenant_id: UUID = Depends(get_tenant_id),
):
    """
    Only fleet_manager can create vehicles.
    Can only create in their own fleet (tenant_id enforced by middleware).
    """
    fleet_id = tenant_id  # Already verified to match their fleet
    
    vehicle = await vehicle_repo.create(
        fleet_id=fleet_id,
        data=data
    )
    return vehicle
```

---

## For Endpoint Configuration

### Authentication vs Public Routes

**These routes bypass authentication:**
- `/api/v1/health` - Health check
- `/api/v1/auth/login` - Login
- `/api/v1/auth/register` - Register
- `/api/v1/auth/refresh` - Refresh token

**All other routes require authentication.**

### Rate Limiting

Automatic by role:
- SUPER_ADMIN: 10,000 requests/hour
- FLEET_MANAGER: 2,000 requests/hour
- DISPATCHER/DRIVER: 1,000 requests/hour
- Anonymous: 100 requests/hour

### Role Definitions

| Role | Description | Permissions |
|------|-------------|-------------|
| SUPER_ADMIN | Platform owner | All 15 permissions |
| FLEET_MANAGER | Fleet owner | Fleet, vehicles, drivers, alerts, analytics |
| DISPATCHER | Operations staff | Read-only (vehicles, fleet, alerts) |
| DRIVER | Vehicle driver | Self-access only |

---

## For Integration into main.py

### Register Middleware

```python
from fastapi import FastAPI
from app.middleware import (
    AuthMiddleware,
    RateLimitMiddleware,
    TenantIsolationMiddleware,
    ErrorHandlerMiddleware,
    RequestLoggingMiddleware,
)

app = FastAPI()

# Register middleware (in this order - they execute in reverse)
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(ErrorHandlerMiddleware)

# Assuming you have redis client
app.add_middleware(RateLimitMiddleware, redis=redis_client)

app.add_middleware(TenantIsolationMiddleware)
app.add_middleware(AuthMiddleware)

# Then add routes
from app.api import vehicle_routes
app.include_router(vehicle_routes.router)
```

---

## For Testing Authentication

### Login to Get Tokens

```bash
# Register user
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "password": "secure_password",
    "full_name": "User Name",
    "role": "fleet_manager",
    "tenant_id": "12345678-1234-5678-1234-567812345678"
  }'

# Login
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "password": "secure_password"
  }'

# Response:
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "expires_in": 1800
}
```

### Use Token in Requests

```bash
# Use access token in Authorization header
curl -X GET http://localhost:8000/api/v1/vehicles \
  -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."

# Refresh token when expired
curl -X POST http://localhost:8000/api/v1/auth/refresh \
  -H "Content-Type: application/json" \
  -d '{
    "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
  }'
```

---

## For Security Audit

### What's Protected

✅ **Authentication:**
- JWT tokens with 30-minute expiration
- Refresh tokens with 7-day expiration
- Bcrypt password hashing (cost 12)

✅ **Authorization:**
- 4 role-based access levels
- 15 granular permissions
- Endpoint-level enforcement

✅ **Multi-Tenancy:**
- Tenant ID from JWT
- Validation at middleware level
- Cross-tenant blocking

✅ **Rate Limiting:**
- Token bucket algorithm
- Role-aware limits
- Redis-backed state

✅ **Error Handling:**
- Exception categorization
- Proper HTTP status codes
- Secure error messages

✅ **Logging:**
- All requests logged
- Unique request IDs for tracing
- Performance monitoring

---

## Common Issues & Solutions

### Issue: "Missing authentication token"
**Solution:** Include Authorization header with Bearer token
```bash
curl -X GET http://localhost:8000/api/v1/vehicles \
  -H "Authorization: Bearer YOUR_TOKEN"
```

### Issue: "Invalid or expired token"
**Solution:** Use refresh endpoint to get new token
```bash
curl -X POST http://localhost:8000/api/v1/auth/refresh \
  -d '{"refresh_token": "YOUR_REFRESH_TOKEN"}'
```

### Issue: "Access denied: tenant mismatch"
**Solution:** Ensure fleet_id in request matches your fleet (from JWT)
```bash
# Your JWT has tenant_id: fleet-123
# Make sure request uses fleet-123
curl -X GET http://localhost:8000/api/v1/fleets/fleet-123/vehicles
```

### Issue: "Too many requests"
**Solution:** You've hit rate limit. Wait and retry. Check rate limit for your role.
- FLEET_MANAGER: 2000/hour
- DRIVER: 1000/hour
- ADMIN: 10000/hour

---

## Configuration

### In app/config.py

```python
# JWT Settings
ACCESS_TOKEN_EXPIRE_MINUTES = 30      # Access token expiry
REFRESH_TOKEN_EXPIRE_DAYS = 7         # Refresh token expiry
ALGORITHM = "HS256"                   # JWT algorithm
SECRET_KEY = "your-secret-key"        # For signing tokens

# Password Settings
PASSWORD_MIN_LENGTH = 8               # Minimum password length
PASSWORD_REQUIRE_UPPER = True         # Require uppercase
PASSWORD_REQUIRE_NUMBER = True        # Require number
```

---

## Next Steps

1. **Integrate middleware into main.py**
2. **Create auth endpoints** (login, register, refresh)
3. **Build REST API endpoints** (Phase 5)
4. **Add integration tests** (Phase 8)

---

**Phase 4 is complete and ready to use!**
