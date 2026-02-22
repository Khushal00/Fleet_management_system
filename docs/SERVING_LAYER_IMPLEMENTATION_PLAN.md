# Serving Layer - Complete Implementation Plan

## 🎯 **PROJECT OVERVIEW**

**Service:** Serving Layer (Read-side API)  
**Tech Stack:** FastAPI + GraphQL + PostGIS + Redis + JWT  
**Architecture:** Layered (API → Business Logic → Data Access → Database)  
**Security:** JWT + RBAC (4 roles)  
**Features:** REST + GraphQL + WebSocket + Geospatial + Smart Dispatch  

**Estimated Time:** 27-35 hours  
**Approach:** Bottom-Up + Test-Driven Development

---

## 📊 **PHASE OVERVIEW**

| Phase | Time | Dependencies | Can Skip? | Status |
|-------|------|--------------|-----------|--------|
| 1. Foundation | 3-4h | None | ❌ No | ⬜ Not Started |
| 2. Data Access | 4-5h | Phase 1 | ❌ No | ⬜ Not Started |
| 3. Business Logic | 4-5h | Phase 1, 2 | ❌ No | ⬜ Not Started |
| 4. Auth & Security | 3-4h | Phase 1, 2 | ❌ No | ⬜ Not Started |
| 5. REST API | 5-6h | Phase 1-4 | ❌ No | ⬜ Not Started |
| 6. GraphQL | 3-4h | Phase 1-5 | ⚠️ Optional | ⬜ Not Started |
| 7. WebSocket | 2-3h | Phase 1-5 | ⚠️ Optional | ⬜ Not Started |
| 8. Integration | 3-4h | All phases | ⚠️ Partial | ⬜ Not Started |

---

## 🏗️ **COMPLETE DIRECTORY STRUCTURE**

```
services/serving/
├── app/
│   ├── __init__.py
│   ├── main.py                      # FastAPI app entry point
│   ├── config.py                    # Configuration management
│   │
│   ├── api/                         # API LAYER
│   │   ├── __init__.py
│   │   ├── deps.py                  # Dependency injection
│   │   └── v1/
│   │       ├── __init__.py
│   │       ├── router.py            # Main router
│   │       └── endpoints/
│   │           ├── __init__.py
│   │           ├── auth.py          # Authentication endpoints
│   │           ├── vehicles.py      # Vehicle endpoints
│   │           ├── fleets.py        # Fleet endpoints
│   │           ├── alerts.py        # Alert endpoints
│   │           ├── analytics.py     # Analytics endpoints
│   │           ├── geospatial.py    # Geospatial endpoints
│   │           ├── dispatch.py      # Dispatch endpoints
│   │           └── websocket.py     # WebSocket endpoints
│   │
│   ├── middleware/                  # MIDDLEWARE LAYER
│   │   ├── __init__.py
│   │   ├── auth.py                  # JWT authentication
│   │   ├── rate_limit.py            # Rate limiting
│   │   ├── tenant_isolation.py      # Multi-tenant isolation
│   │   ├── logging.py               # Request logging
│   │   └── error_handler.py         # Global error handling
│   │
│   ├── services/                    # BUSINESS LOGIC LAYER
│   │   ├── __init__.py
│   │   ├── query_service.py         # Query operations
│   │   ├── analytics_service.py     # Analytics & aggregations
│   │   ├── geospatial_service.py    # Geospatial operations
│   │   ├── dispatch_service.py      # Smart dispatch logic
│   │   ├── realtime_service.py      # Real-time updates
│   │   ├── cache_service.py         # Caching logic
│   │   ├── auth_service.py          # Authentication logic
│   │   └── websocket_manager.py     # WebSocket management
│   │
│   ├── repositories/                # DATA ACCESS LAYER
│   │   ├── __init__.py
│   │   ├── base.py                  # Base repository
│   │   ├── user_repository.py       # User data access
│   │   ├── vehicle_repository.py    # Vehicle data access
│   │   ├── fleet_repository.py      # Fleet data access
│   │   ├── alert_repository.py      # Alert data access
│   │   ├── telemetry_repository.py  # Telemetry data access
│   │   ├── driver_repository.py     # Driver data access
│   │   ├── assignment_repository.py # Assignment data access
│   │   └── geospatial_repository.py # Geospatial queries (PostGIS)
│   │
│   ├── models/                      # PYDANTIC MODELS
│   │   ├── __init__.py
│   │   ├── common.py                # Pagination, filters, responses
│   │   ├── auth.py                  # Auth models
│   │   ├── vehicle.py               # Vehicle models
│   │   ├── fleet.py                 # Fleet models
│   │   ├── alert.py                 # Alert models
│   │   ├── telemetry.py             # Telemetry models
│   │   ├── analytics.py             # Analytics models
│   │   ├── driver.py                # Driver models
│   │   └── dispatch.py              # Dispatch models
│   │
│   ├── graphql/                     # GRAPHQL LAYER
│   │   ├── __init__.py
│   │   ├── schema.py                # GraphQL schema
│   │   ├── types.py                 # GraphQL types
│   │   ├── resolvers.py             # GraphQL resolvers
│   │   └── context.py               # GraphQL context (auth)
│   │
│   ├── core/                        # CORE UTILITIES
│   │   ├── __init__.py
│   │   ├── security.py              # JWT, password hashing
│   │   ├── permissions.py           # RBAC permissions
│   │   ├── database.py              # Database connection
│   │   ├── redis.py                 # Redis connection
│   │   └── cache.py                 # Cache utilities
│   │
│   └── utils/                       # HELPER UTILITIES
│       ├── __init__.py
│       ├── datetime.py              # Datetime helpers
│       ├── geospatial.py            # Geospatial calculations
│       └── validators.py            # Custom validators
│
├── tests/                           # TESTS
│   ├── __init__.py
│   ├── conftest.py                  # Pytest fixtures
│   ├── test_core/
│   ├── test_repositories/
│   ├── test_services/
│   ├── test_api/
│   ├── test_graphql/
│   └── test_integration/
│
├── scripts/                         # UTILITY SCRIPTS
│   ├── init_db.py                   # Database initialization
│   ├── create_users.py              # Create test users
│   └── seed_data.py                 # Seed test data
│
├── Dockerfile                       # Docker configuration
├── requirements.txt                 # Python dependencies
├── .env.example                     # Environment variables template
├── .env                             # Environment variables (gitignored)
└── README.md                        # Documentation
```

---

## 📦 **DEPENDENCIES (requirements.txt)**

```txt
# Web framework
fastapi==0.109.0
uvicorn[standard]==0.27.0
python-multipart==0.0.6

# Database
asyncpg==0.29.0
psycopg2-binary==2.9.9

# Redis
redis[hiredis]==5.0.1

# Authentication
python-jose[cryptography]==3.3.0
passlib[bcrypt]==1.7.4

# Validation
pydantic==2.5.3
pydantic-settings==2.1.0
email-validator==2.1.0

# GraphQL
strawberry-graphql[fastapi]==0.219.0

# WebSocket
websockets==12.0

# Utilities
python-dateutil==2.8.2
pytz==2023.3

# Testing
pytest==7.4.4
pytest-asyncio==0.23.3
httpx==0.26.0
```

---

## 🔐 **RBAC ROLES & PERMISSIONS**

### **4 Roles:**

1. **SUPER_ADMIN** - Platform owner (full access to all tenants)
2. **FLEET_MANAGER** - Company owner (full access to their fleet)
3. **DISPATCHER** - Operations staff (limited operational access)
4. **DRIVER** - Vehicle driver (access to own vehicle only)

### **Permissions:**

```python
# Vehicle permissions
VEHICLES_READ = "vehicles:read"
VEHICLES_WRITE = "vehicles:write"
VEHICLES_DELETE = "vehicles:delete"

# Fleet permissions
FLEET_READ = "fleet:read"
FLEET_WRITE = "fleet:write"
FLEET_MANAGE = "fleet:manage"

# Alert permissions
ALERTS_READ = "alerts:read"
ALERTS_WRITE = "alerts:write"
ALERTS_ACKNOWLEDGE = "alerts:acknowledge"

# Analytics permissions
ANALYTICS_READ = "analytics:read"
ANALYTICS_EXPORT = "analytics:export"

# Driver permissions
DRIVER_READ = "driver:read"
DRIVER_WRITE = "driver:write"

# Admin permissions
ADMIN_USERS = "admin:users"
ADMIN_SETTINGS = "admin:settings"
```

### **Role-Permission Mapping:**

| Permission | SUPER_ADMIN | FLEET_MANAGER | DISPATCHER | DRIVER |
|------------|-------------|---------------|------------|--------|
| VEHICLES_READ | ✅ | ✅ | ✅ | ✅ (own only) |
| VEHICLES_WRITE | ✅ | ✅ | ❌ | ❌ |
| FLEET_READ | ✅ | ✅ | ✅ | ❌ |
| ALERTS_READ | ✅ | ✅ | ✅ | ✅ (own only) |
| ALERTS_ACKNOWLEDGE | ✅ | ✅ | ✅ | ❌ |
| ANALYTICS_READ | ✅ | ✅ | ❌ | ❌ |
| DRIVER_READ | ✅ | ✅ | ✅ | ✅ (own only) |
| ADMIN_USERS | ✅ | ❌ | ❌ | ❌ |

---

## 📋 **DETAILED PHASE BREAKDOWN**

---

## **PHASE 1: FOUNDATION SETUP** ⏱️ 3-4 hours

### **Goal:**
Establish project structure, database connections, and core configuration. Everything else depends on this.

### **What You'll Build:**

#### **1.1 Project Structure** (30 min)
- Create complete directory structure
- Initialize all `__init__.py` files
- Setup basic file templates

#### **1.2 Configuration Management** (30 min)
**Files:**
- `app/config.py` - Centralized settings using Pydantic Settings
- `.env` - Environment variables
- `.env.example` - Template for environment variables

**Key Settings:**
```python
# Database
DATABASE_URL = "postgresql://fleet_user:fleet_password@localhost:5432/fleet_monitor"

# Redis
REDIS_URL = "redis://localhost:6379/0"

# JWT
SECRET_KEY = "your-secret-key-here"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30
REFRESH_TOKEN_EXPIRE_DAYS = 7

# API
API_V1_PREFIX = "/api/v1"
PROJECT_NAME = "Fleet Monitor - Serving API"
PORT = 8002
```

#### **1.3 Database Connection Pool** (45 min)
**Files:**
- `app/core/database.py`

**Features:**
- AsyncPG connection pool (min=10, max=50 connections)
- Connection lifecycle management (startup/shutdown)
- Error handling and retry logic
- Health check function

**Test:**
```bash
python -c "
from app.core.database import get_db_pool
import asyncio
async def test():
    pool = await get_db_pool()
    async with pool.acquire() as conn:
        result = await conn.fetchval('SELECT 1')
        print(f'✅ Database connected: {result}')
asyncio.run(test())
"
```

#### **1.4 Redis Connection** (30 min)
**Files:**
- `app/core/redis.py`

**Features:**
- Redis async client with connection pooling
- Pub/Sub support for real-time updates
- Health check function
- Graceful shutdown

**Test:**
```bash
python -c "
from app.core.redis import get_redis
import asyncio
async def test():
    redis = await get_redis()
    await redis.set('test_key', 'test_value')
    value = await redis.get('test_key')
    print(f'✅ Redis connected: {value}')
asyncio.run(test())
"
```

#### **1.5 PostGIS Setup** (45 min)
**Files:**
- `scripts/init_db.py`

**Tasks:**
```sql
-- Enable PostGIS extension
CREATE EXTENSION IF NOT EXISTS postgis;

-- Verify installation
SELECT PostGIS_Version();

-- Add geography column to vehicle_telemetry
ALTER TABLE vehicle_telemetry
ADD COLUMN IF NOT EXISTS location_point geography(POINT, 4326);

-- Create spatial index (CRITICAL for performance)
CREATE INDEX IF NOT EXISTS idx_telemetry_location_point
ON vehicle_telemetry USING GIST (location_point);

-- Update existing data
UPDATE vehicle_telemetry
SET location_point = ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography
WHERE location_point IS NULL;
```

**Test:**
```bash
# Run initialization script
python scripts/init_db.py

# Verify PostGIS
psql -U fleet_user -d fleet_monitor -c "SELECT PostGIS_Version();"

# Verify spatial index
psql -U fleet_user -d fleet_monitor -c "\di idx_telemetry_location_point"
```

#### **1.6 Database Schema Extensions** (1 hour)
**Files:**
- `scripts/init_db.py`

**New Tables:**

```sql
-- Users table for authentication
CREATE TABLE IF NOT EXISTS users (
    user_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(255) NOT NULL,
    tenant_id VARCHAR(100) NOT NULL,  -- fleet_id for multi-tenancy
    role VARCHAR(50) NOT NULL,  -- 'super_admin', 'fleet_manager', 'dispatcher', 'driver'
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),

    CONSTRAINT fk_tenant FOREIGN KEY (tenant_id) REFERENCES fleets(fleet_id)
);

CREATE INDEX idx_users_email ON users(email);
CREATE INDEX idx_users_tenant ON users(tenant_id);

-- Refresh tokens for JWT
CREATE TABLE IF NOT EXISTS refresh_tokens (
    token_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    token_hash VARCHAR(255) NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),

    CONSTRAINT fk_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE INDEX idx_refresh_tokens_user ON refresh_tokens(user_id);

-- Drivers table for dispatch logic
CREATE TABLE IF NOT EXISTS drivers (
    driver_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    phone VARCHAR(20),
    email VARCHAR(255),
    fleet_id VARCHAR(100) NOT NULL,
    current_vehicle_id VARCHAR(50),
    status VARCHAR(50) DEFAULT 'off_duty',  -- 'on_duty', 'off_duty', 'on_break'
    rating DECIMAL(3,2) DEFAULT 5.0,  -- 0.00 to 5.00
    total_deliveries INTEGER DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),

    CONSTRAINT fk_fleet FOREIGN KEY (fleet_id) REFERENCES fleets(fleet_id),
    CONSTRAINT fk_vehicle FOREIGN KEY (current_vehicle_id) REFERENCES vehicles(vehicle_id)
);

CREATE INDEX idx_drivers_fleet ON drivers(fleet_id);
CREATE INDEX idx_drivers_vehicle ON drivers(current_vehicle_id);
```

**Vehicle Table Extensions:**
```sql
-- Add vehicle metadata for dispatch logic
ALTER TABLE vehicles ADD COLUMN IF NOT EXISTS vehicle_type VARCHAR(50);
ALTER TABLE vehicles ADD COLUMN IF NOT EXISTS max_capacity_kg DECIMAL(10,2);
ALTER TABLE vehicles ADD COLUMN IF NOT EXISTS has_refrigeration BOOLEAN DEFAULT false;
```

### **Testing Phase 1:**

```bash
# Test all connections and setup
pytest tests/test_core/ -v

# Or test individually:
python -c "from app.core.database import get_db_pool; import asyncio; asyncio.run(get_db_pool())"
python -c "from app.core.redis import get_redis; import asyncio; asyncio.run(get_redis())"
psql -U fleet_user -d fleet_monitor -c "SELECT PostGIS_Version();"
```

### **Success Criteria:**
- ✅ All connections work (DB, Redis)
- ✅ PostGIS extension enabled
- ✅ All tables created with proper indexes
- ✅ Spatial indexes created
- ✅ Pydantic models validate correctly
- ✅ No import errors

### **Deliverables:**
- Complete project structure
- Working database connection pool
- Working Redis connection
- PostGIS enabled with spatial indexes
- All database tables created
- All Pydantic models defined and tested

---

## **PHASE 2: DATA ACCESS LAYER** ⏱️ 4-5 hours

### **Goal:**
Build repositories that handle all database queries. Test each repository independently.

### **What You'll Build:**

#### **2.1 Base Repository** (45 min)
**Files:** `app/repositories/base.py`

**Methods:**
- `get_by_id(id)` - Get single record
- `get_all(filters, pagination)` - Get multiple records with filtering
- `create(data)` - Insert new record
- `update(id, data)` - Update existing record
- `delete(id)` - Delete record
- `exists(id)` - Check if record exists
- `count(filters)` - Count records

#### **2.2 User Repository** (45 min)
**Files:** `app/repositories/user_repository.py`

**Methods:**
- `get_by_email(email)` - Find user by email
- `get_by_id(user_id)` - Get user by ID
- `create_user(user_data)` - Create new user
- `update_user(user_id, data)` - Update user
- `get_user_with_permissions(user_id)` - Get user with role permissions
- `verify_credentials(email, password)` - Verify login credentials

**Test:**
```python
user = await user_repo.create_user({
    "email": "test@example.com",
    "password_hash": "hashed_password",
    "full_name": "Test User",
    "tenant_id": "fleet_delhi_jaipur",
    "role": "fleet_manager"
})
retrieved = await user_repo.get_by_email("test@example.com")
assert retrieved.user_id == user.user_id
```

#### **2.3 Fleet Repository** (45 min)
**Files:** `app/repositories/fleet_repository.py`

**Methods:**
- `get_by_id(fleet_id)` - Get fleet details
- `get_all_fleets()` - Get all fleets
- `get_fleet_summary(fleet_id)` - Get fleet summary (vehicle count, active count, etc.)
- `get_fleet_statistics(fleet_id, period)` - Get fleet statistics

#### **2.4 Vehicle Repository** (1 hour)
**Files:** `app/repositories/vehicle_repository.py`

**Methods:**
- `get_by_id(vehicle_id, tenant_id)` - Get vehicle with tenant isolation
- `get_vehicles_by_fleet(fleet_id, filters, pagination)` - Get vehicles for fleet
- `get_active_vehicles(fleet_id)` - Get only active vehicles
- `get_vehicle_current_state(vehicle_id)` - Get latest telemetry
- `search_vehicles(fleet_id, query)` - Search vehicles
- `count_by_fleet(fleet_id)` - Count vehicles in fleet
- `count_active(fleet_id)` - Count active vehicles

**Test:**
```python
# Test tenant isolation
vehicles = await vehicle_repo.get_vehicles_by_fleet(
    fleet_id="fleet_delhi_jaipur",
    filters={},
    pagination={"page": 1, "limit": 10}
)
assert len(vehicles) > 0

# Test wrong tenant (should fail)
try:
    vehicle = await vehicle_repo.get_by_id(
        vehicle_id="VH-0001",
        tenant_id="fleet_mumbai_pune"  # Wrong tenant
    )
    assert False, "Should have raised PermissionError"
except PermissionError:
    pass  # Expected
```

#### **2.5 Telemetry Repository** (1 hour)
**Files:** `app/repositories/telemetry_repository.py`

**Methods:**
- `get_latest_telemetry(vehicle_id)` - Get most recent telemetry
- `get_telemetry_history(vehicle_id, start_time, end_time, interval)` - Get time-series data
- `get_location_history(vehicle_id, start_time, end_time)` - Get location trail
- `get_telemetry_aggregates(fleet_id, period)` - Get aggregated metrics
- `get_avg_fuel(fleet_id)` - Get average fuel level

#### **2.6 Alert Repository** (45 min)
**Files:** `app/repositories/alert_repository.py`

**Methods:**
- `get_active_alerts(fleet_id)` - Get unacknowledged alerts
- `get_alerts_by_vehicle(vehicle_id)` - Get alerts for specific vehicle
- `get_alert_by_id(alert_id)` - Get single alert
- `acknowledge_alert(alert_id, user_id, notes)` - Mark alert as acknowledged
- `get_alert_statistics(fleet_id, period)` - Get alert stats
- `count_active(fleet_id)` - Count active alerts

#### **2.7 Geospatial Repository** (1 hour)
**Files:** `app/repositories/geospatial_repository.py`

**Methods:**
- `find_nearby_vehicles(lat, lng, radius_km, fleet_id)` - Find vehicles within radius using PostGIS
- `check_geofence(vehicle_id, center_lat, center_lng, radius_km)` - Check if vehicle is inside geofence
- `get_route(vehicle_id, start_time, end_time)` - Get vehicle route
- `calculate_distance(lat1, lng1, lat2, lng2)` - Calculate distance between two points

**PostGIS Query Example:**
```sql
SELECT
    vehicle_id,
    ST_Distance(
        location_point,
        ST_SetSRID(ST_MakePoint($2, $1), 4326)::geography
    ) / 1000 AS distance_km
FROM vehicle_telemetry
WHERE ST_DWithin(
    location_point,
    ST_SetSRID(ST_MakePoint($2, $1), 4326)::geography,
    $3 * 1000  -- radius in meters
)
ORDER BY distance_km;
```

**Test:**
```python
nearby = await geo_repo.find_nearby_vehicles(
    latitude=28.7041,
    longitude=77.1025,
    radius_km=5,
    fleet_id="fleet_delhi_jaipur"
)
assert isinstance(nearby, list)
for vehicle in nearby:
    assert vehicle["distance_km"] <= 5
```

#### **2.8 Driver Repository** (30 min)
**Files:** `app/repositories/driver_repository.py`

**Methods:**
- `get_by_id(driver_id)` - Get driver details
- `get_by_vehicle(vehicle_id)` - Get driver assigned to vehicle
- `get_drivers_by_fleet(fleet_id)` - Get all drivers in fleet
- `update_driver_status(driver_id, status)` - Update driver status

#### **2.9 Assignment Repository** (30 min)
**Files:** `app/repositories/assignment_repository.py`

**Methods:**
- `get_current_assignment(vehicle_id)` - Get active assignment for vehicle
- `create_assignment(assignment_data)` - Create new assignment
- `update_assignment_status(assignment_id, status)` - Update assignment status
- `get_active_assignments(fleet_id)` - Get all active assignments

### **Testing Phase 2:**

```bash
# Run all repository tests
pytest tests/test_repositories/ -v

# Test individual repositories
pytest tests/test_repositories/test_user_repository.py -v
pytest tests/test_repositories/test_vehicle_repository.py -v
pytest tests/test_repositories/test_geospatial_repository.py -v
```

### **Success Criteria:**
- ✅ All repositories work independently
- ✅ All database queries tested
- ✅ Multi-tenant filtering works correctly
- ✅ Pagination works
- ✅ PostGIS queries work and are fast
- ✅ Error handling works

### **Deliverables:**
- 9 working repositories
- Unit tests for each repository
- Test data seeded in database

---

## **PHASE 3: BUSINESS LOGIC LAYER** ⏱️ 4-5 hours

### **Goal:**
Build services that orchestrate repositories and implement business rules.

### **What You'll Build:**

#### **3.1 Query Service** (1 hour)
**Files:** `app/services/query_service.py`

**Methods:**
- `get_vehicle_details(vehicle_id, user_tenant_id)` - Get complete vehicle info
- `get_fleet_summary(fleet_id, user_tenant_id)` - Get fleet overview
- `search_vehicles(fleet_id, query, user_tenant_id)` - Search vehicles
- `get_vehicle_location(vehicle_id, user_tenant_id)` - Get current location
- `get_vehicle_history(vehicle_id, start_time, end_time, user_tenant_id)` - Get historical data

**Business Logic:**
- Tenant isolation enforcement
- Data aggregation from multiple repositories
- Response formatting
- Permission checking

**Test:**
```python
service = QueryService()
details = await service.get_vehicle_details(
    vehicle_id="VH-0001",
    user_tenant_id="fleet_delhi_jaipur"
)
assert details.vehicle_id == "VH-0001"

# Test tenant isolation
try:
    details = await service.get_vehicle_details(
        vehicle_id="VH-0001",
        user_tenant_id="fleet_mumbai_pune"  # Wrong tenant
    )
    assert False, "Should have raised PermissionError"
except PermissionError:
    pass
```

#### **3.2 Cache Service** (45 min)
**Files:** `app/services/cache_service.py`

**Methods:**
- `get_vehicle_location(vehicle_id)` - Get cached location
- `set_vehicle_location(vehicle_id, location, ttl=30)` - Cache location
- `get_fleet_summary(fleet_id)` - Get cached fleet summary
- `set_fleet_summary(fleet_id, summary, ttl=60)` - Cache summary
- `get_query_result(query_hash)` - Get cached query result
- `set_query_result(query_hash, result, ttl=120)` - Cache query
- `invalidate_fleet_cache(fleet_id)` - Clear fleet cache

**Cache TTL Strategy:**
- Vehicle location: 30 seconds
- Fleet summary: 60 seconds
- Query results: 2 minutes
- Analytics: 5 minutes

**Test:**
```python
cache = CacheService()

# Set cache
await cache.set_vehicle_location("VH-0001", {
    "latitude": 28.7041,
    "longitude": 77.1025
}, ttl=30)

# Get from cache
cached = await cache.get_vehicle_location("VH-0001")
assert cached["latitude"] == 28.7041

# Wait for TTL
await asyncio.sleep(31)
expired = await cache.get_vehicle_location("VH-0001")
assert expired is None
```

#### **3.3 Analytics Service** (1 hour)
**Files:** `app/services/analytics_service.py`

**Methods:**
- `get_fleet_overview(fleet_id, period)` - Get fleet metrics
- `get_fuel_analytics(fleet_id, start_date, end_date)` - Fuel consumption analysis
- `get_driver_analytics(fleet_id, period)` - Driver performance metrics
- `get_alert_statistics(fleet_id, period)` - Alert trends
- `calculate_trends(fleet_id, metric, period)` - Calculate trends

**Test:**
```python
analytics = AnalyticsService()
overview = await analytics.get_fleet_overview(
    fleet_id="fleet_delhi_jaipur",
    period="day"
)
assert "total_distance_km" in overview
assert overview["total_distance_km"] > 0
```

#### **3.4 Geospatial Service** (45 min)
**Files:** `app/services/geospatial_service.py`

**Methods:**
- `find_nearby_vehicles(lat, lng, radius_km, fleet_id)` - Find vehicles within radius
- `check_geofence(vehicle_id, geofence_config)` - Check geofence violations
- `calculate_route(vehicle_id, start_time, end_time)` - Calculate route
- `calculate_eta(distance_km, current_speed_kmh)` - Estimate arrival time

#### **3.5 Dispatch Service** (1.5 hours)
**Files:** `app/services/dispatch_service.py`

**Methods:**
- `find_available_vehicles_for_dispatch(delivery_location, required_capacity_kg, urgency, item_type)` - Smart vehicle matching
- `rank_vehicles(vehicles, urgency)` - Rank vehicles by suitability
- `get_current_load(vehicle_id)` - Calculate current vehicle load

**Business Logic:**
```python
# Multi-criteria filtering:
# 1. Location (nearby using PostGIS)
# 2. Availability (not already assigned)
# 3. Capacity (can carry the load)
# 4. Current load (has space)
# 5. Vehicle type (suitable for item)
# 6. Driver status (on duty, not on break)
# 7. Driver rating (for urgent deliveries)
# 8. Fuel level (sufficient for delivery)

# Ranking algorithm:
# - Distance score (40 points max)
# - Driver rating score (30 points max)
# - Capacity score (20 points max)
# - Fuel score (10 points max)
```

**Test:**
```python
dispatch = DispatchService()
result = await dispatch.find_available_vehicles_for_dispatch(
    delivery_location={"lat": 28.6315, "lng": 77.2167},
    required_capacity_kg=500,
    urgency="urgent",
    item_type="perishable"
)
assert len(result) > 0
assert result[0]["match_score"] > 0
assert result[0]["vehicle_type"] == "refrigerated_truck"
```

#### **3.6 Real-time Service** (45 min)
**Files:** `app/services/realtime_service.py`

**Methods:**
- `subscribe_to_fleet_updates(fleet_id)` - Subscribe to Redis Pub/Sub
- `publish_vehicle_update(vehicle_id, data)` - Publish update
- `manage_websocket_connections()` - Manage WebSocket clients

### **Testing Phase 3:**

```bash
# Run all service tests
pytest tests/test_services/ -v

# Test individual services
pytest tests/test_services/test_query_service.py -v
pytest tests/test_services/test_dispatch_service.py -v
pytest tests/test_services/test_cache_service.py -v
```

### **Success Criteria:**
- ✅ All services work independently
- ✅ Business logic tested thoroughly
- ✅ Caching works correctly
- ✅ Multi-tenant isolation enforced
- ✅ Dispatch logic returns correct results
- ✅ Integration with repositories works

### **Deliverables:**
- 6 working services
- Unit tests for each service
- Integration tests (service + repository)

---

## **PHASE 4: AUTHENTICATION & SECURITY** ⏱️ 3-4 hours

### **Goal:**
Implement JWT authentication, RBAC with 4 roles, and security middleware.

### **What You'll Build:**

#### **4.1 Security Core** (1 hour)
**Files:** `app/core/security.py`

**Features:**
```python
# Password hashing (bcrypt)
def hash_password(password: str) -> str
def verify_password(plain_password: str, hashed: str) -> bool

# JWT tokens
def create_access_token(data: dict, expires_delta: timedelta = None) -> str
def create_refresh_token(data: dict) -> str
def decode_token(token: str) -> dict
def verify_token(token: str) -> dict
```

**Test:**
```python
# Test password hashing
hashed = hash_password("SecurePass123!")
assert verify_password("SecurePass123!", hashed) == True
assert verify_password("WrongPass", hashed) == False

# Test JWT
token = create_access_token({
    "sub": "user_123",
    "tenant_id": "fleet_delhi_jaipur",
    "role": "fleet_manager"
})
payload = decode_token(token)
assert payload["sub"] == "user_123"
```

#### **4.2 Permissions System** (1 hour)
**Files:** `app/core/permissions.py`

**Features:**
```python
class Permission(Enum):
    VEHICLES_READ = "vehicles:read"
    VEHICLES_WRITE = "vehicles:write"
    VEHICLES_DELETE = "vehicles:delete"
    FLEET_READ = "fleet:read"
    FLEET_WRITE = "fleet:write"
    ALERTS_READ = "alerts:read"
    ALERTS_ACKNOWLEDGE = "alerts:acknowledge"
    ANALYTICS_READ = "analytics:read"
    DRIVER_READ = "driver:read"
    DRIVER_WRITE = "driver:write"
    ADMIN_USERS = "admin:users"
    ADMIN_SETTINGS = "admin:settings"

class Role(Enum):
    SUPER_ADMIN = "super_admin"
    FLEET_MANAGER = "fleet_manager"
    DISPATCHER = "dispatcher"
    DRIVER = "driver"

ROLE_PERMISSIONS = {
    Role.SUPER_ADMIN: [all permissions],
    Role.FLEET_MANAGER: [most permissions except admin],
    Role.DISPATCHER: [operational permissions],
    Role.DRIVER: [limited read permissions]
}

def has_permission(role: Role, permission: Permission) -> bool
def get_permissions_for_role(role: Role) -> Set[Permission]
def require_permission(permission: Permission):  # Decorator
```

**Test:**
```python
# Test permissions
assert has_permission(Role.FLEET_MANAGER, Permission.VEHICLES_READ) == True
assert has_permission(Role.DRIVER, Permission.ADMIN_USERS) == False

# Test decorator
@require_permission(Permission.VEHICLES_WRITE)
async def update_vehicle():
    pass
```

#### **4.3 Auth Service** (1 hour)
**Files:** `app/services/auth_service.py`

**Methods:**
- `register_user(user_data)` - Create new user account
- `login(email, password)` - Authenticate and return tokens
- `refresh_token(refresh_token)` - Get new access token
- `logout(refresh_token)` - Invalidate refresh token
- `get_current_user(token)` - Get user from token
- `change_password(user_id, old_password, new_password)` - Change password

**Test:**
```python
auth = AuthService()

# Register
user = await auth.register_user({
    "email": "test@example.com",
    "password": "SecurePass123!",
    "full_name": "Test User",
    "tenant_id": "fleet_delhi_jaipur",
    "role": "fleet_manager"
})

# Login
tokens = await auth.login("test@example.com", "SecurePass123!")
assert "access_token" in tokens
assert "refresh_token" in tokens

# Refresh
new_tokens = await auth.refresh_token(tokens["refresh_token"])
assert new_tokens["access_token"] != tokens["access_token"]
```

#### **4.4 Middleware** (1 hour)
**Files:**
- `app/middleware/auth.py` - JWT authentication
- `app/middleware/tenant_isolation.py` - Multi-tenant filtering
- `app/middleware/rate_limit.py` - Rate limiting
- `app/middleware/logging.py` - Request logging
- `app/middleware/error_handler.py` - Global error handling

**Features:**

**Auth Middleware:**
```python
async def get_current_user_from_token(token: str) -> User:
    # Decode JWT
    # Verify token
    # Load user from database
    # Return user object
```

**Rate Limiting:**
```python
async def check_rate_limit(identifier: str, max_requests: int, window_seconds: int):
    # Use Redis for rate limiting
    # Token bucket algorithm
    # Return True if allowed, False if rate limited
```

**Tenant Isolation:**
```python
async def enforce_tenant_isolation(user: User, resource_tenant_id: str):
    # Check if user can access resource
    # SUPER_ADMIN can access all tenants
    # Others can only access their own tenant
```

### **Testing Phase 4:**

```bash
# Test security
pytest tests/test_core/test_security.py -v
pytest tests/test_core/test_permissions.py -v

# Test auth service
pytest tests/test_services/test_auth_service.py -v

# Test middleware
pytest tests/test_middleware/ -v
```

### **Success Criteria:**
- ✅ Password hashing works securely
- ✅ JWT tokens work correctly
- ✅ Token refresh works
- ✅ 4 roles configured correctly
- ✅ Permissions work as expected
- ✅ Middleware logic works
- ✅ Rate limiting works

### **Deliverables:**
- Working authentication system
- 4 RBAC roles configured
- All middleware implemented
- Security tests passing

## **PHASE 5: REST API LAYER** ⏱️ 5-6 hours

### **Goal:**
Build all REST API endpoints with authentication and authorization.

### **What You'll Build:**

#### **5.1 FastAPI App Setup** (30 min)
**Files:**
- `app/main.py`
- `app/api/deps.py`

**Features:**
```python
# FastAPI app
app = FastAPI(
    title="Fleet Monitor - Serving API",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

# Custom middleware
app.add_middleware(AuthMiddleware)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(LoggingMiddleware)
app.add_middleware(ErrorHandlerMiddleware)

# Health check
@app.get("/health")
async def health_check():
    return {"status": "healthy"}
```

**Test:**
```bash
# Start server
uvicorn app.main:app --reload --port 8002

# Test health check
curl http://localhost:8002/health
```

#### **5.2 Auth Endpoints** (1 hour)
**Files:** `app/api/v1/endpoints/auth.py`

**Endpoints:**
- `POST /api/v1/auth/register` - Register new user
- `POST /api/v1/auth/login` - Login and get tokens
- `POST /api/v1/auth/refresh` - Refresh access token
- `POST /api/v1/auth/logout` - Logout (invalidate refresh token)
- `GET /api/v1/auth/me` - Get current user info

**Test:**
```bash
# Register
curl -X POST http://localhost:8002/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"test@example.com","password":"Pass123!","full_name":"Test","tenant_id":"fleet_delhi_jaipur","role":"fleet_manager"}'

# Login
curl -X POST http://localhost:8002/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"test@example.com","password":"Pass123!"}'

# Get current user
curl http://localhost:8002/api/v1/auth/me \
  -H "Authorization: Bearer <access_token>"
```

#### **5.3 Fleet Endpoints** (1 hour)
**Files:** `app/api/v1/endpoints/fleets.py`

**Endpoints:**
- `GET /api/v1/fleets` - Get all fleets (SUPER_ADMIN only)
- `GET /api/v1/fleets/{fleet_id}` - Get fleet details
- `GET /api/v1/fleets/{fleet_id}/summary` - Get fleet summary
- `GET /api/v1/fleets/{fleet_id}/statistics` - Get fleet statistics

#### **5.4 Vehicle Endpoints** (1.5 hours)
**Files:** `app/api/v1/endpoints/vehicles.py`

**Endpoints:**
- `GET /api/v1/vehicles` - Get all vehicles (with pagination)
- `GET /api/v1/vehicles/{vehicle_id}` - Get vehicle details
- `GET /api/v1/vehicles/{vehicle_id}/location/latest` - Get current location
- `GET /api/v1/vehicles/{vehicle_id}/location/history` - Get location history
- `GET /api/v1/vehicles/{vehicle_id}/telemetry` - Get telemetry data
- `GET /api/v1/vehicles/{vehicle_id}/statistics` - Get vehicle statistics

#### **5.5 Alert Endpoints** (45 min)
**Files:** `app/api/v1/endpoints/alerts.py`

**Endpoints:**
- `GET /api/v1/alerts` - Get all alerts (with filters)
- `GET /api/v1/alerts/{alert_id}` - Get alert details
- `POST /api/v1/alerts/{alert_id}/acknowledge` - Acknowledge alert
- `GET /api/v1/vehicles/{vehicle_id}/alerts` - Get alerts for vehicle
- `GET /api/v1/alerts/statistics` - Get alert statistics

#### **5.6 Geospatial Endpoints** (45 min)
**Files:** `app/api/v1/endpoints/geospatial.py`

**Endpoints:**
- `GET /api/v1/geospatial/nearby` - Find nearby vehicles
- `POST /api/v1/geospatial/geofence/check` - Check geofence
- `GET /api/v1/geospatial/route` - Get vehicle route

#### **5.7 Analytics Endpoints** (45 min)
**Files:** `app/api/v1/endpoints/analytics.py`

**Endpoints:**
- `GET /api/v1/analytics/fleet/{fleet_id}/overview` - Fleet overview
- `GET /api/v1/analytics/fleet/{fleet_id}/fuel` - Fuel analytics
- `GET /api/v1/analytics/fleet/{fleet_id}/drivers` - Driver analytics
- `GET /api/v1/analytics/fleet/{fleet_id}/heatmap` - Location heatmap

#### **5.8 Dispatch Endpoints** (30 min)
**Files:** `app/api/v1/endpoints/dispatch.py`

**Endpoints:**
- `POST /api/v1/dispatch/find-available-vehicles` - Find available vehicles
- `POST /api/v1/dispatch/assign-vehicle` - Assign vehicle to delivery
- `GET /api/v1/dispatch/assignments` - Get all assignments

### **Testing Phase 5:**

```bash
# Run API tests
pytest tests/test_api/ -v

# Test authentication
pytest tests/test_api/test_auth.py -v

# Test tenant isolation
pytest tests/test_api/test_tenant_isolation.py -v

# Test RBAC
pytest tests/test_api/test_rbac.py -v
```

### **Success Criteria:**
- ✅ All endpoints return correct data
- ✅ Authentication works
- ✅ Tenant isolation works
- ✅ RBAC works (different roles see different data)
- ✅ Pagination works
- ✅ Error handling works
- ✅ Rate limiting works
- ✅ API documentation auto-generated

### **Deliverables:**
- 30+ working REST endpoints
- API documentation (Swagger/ReDoc)
- Postman collection
- API tests passing

---

## **PHASE 6: GRAPHQL LAYER** ⏱️ 3-4 hours

### **Goal:**
Add GraphQL API for efficient multi-resource queries.

### **What You'll Build:**

#### **6.1 GraphQL Schema** (1.5 hours)
**Files:**
- `app/graphql/schema.py`
- `app/graphql/types.py`

**Types:**
```graphql
type Vehicle {
  vehicle_id: String!
  fleet_id: String!
  status: String!
  location: Location
  current_state: VehicleState
  alerts: [Alert!]!
  driver: Driver
}

type Location {
  latitude: Float!
  longitude: Float!
  timestamp: DateTime!
}

type VehicleState {
  speed_kmh: Float!
  fuel_pct: Float!
  engine_temp_celsius: Float!
}

type Query {
  vehicle(id: String!): Vehicle
  vehicles(fleetId: String!, page: Int, limit: Int): VehicleConnection
  fleet(id: String!): Fleet
  alerts(fleetId: String!, status: String): [Alert!]!
}
```

#### **6.2 GraphQL Resolvers** (1.5 hours)
**Files:** `app/graphql/resolvers.py`

**Resolvers:**
```python
async def resolve_vehicle(info, id: str):
    # Get vehicle with all nested data
    pass

async def resolve_vehicles(info, fleetId: str, page: int, limit: int):
    # Get vehicles with pagination
    pass

async def resolve_fleet(info, id: str):
    # Get fleet with summary
    pass
```

#### **6.3 GraphQL Authentication** (30 min)
**Files:** `app/graphql/context.py`

**Features:**
- Extract JWT from headers
- Validate token
- Add user to context
- Enforce permissions in resolvers

#### **6.4 GraphQL Endpoint** (30 min)
**Files:** `app/main.py`

**Setup:**
```python
from strawberry.fastapi import GraphQLRouter

graphql_app = GraphQLRouter(schema)
app.include_router(graphql_app, prefix="/graphql")
```

### **Testing Phase 6:**

```bash
# Start server
uvicorn app.main:app --reload --port 8002

# Open GraphQL playground
open http://localhost:8002/graphql

# Test query
query {
  vehicle(id: "VH-0001") {
    vehicle_id
    status
    location {
      latitude
      longitude
    }
    current_state {
      speed_kmh
      fuel_pct
    }
    alerts {
      alert_type
      severity
    }
  }
}
```

### **Success Criteria:**
- ✅ GraphQL schema defined
- ✅ All resolvers work
- ✅ Authentication works
- ✅ Nested queries work efficiently
- ✅ GraphQL playground accessible

### **Deliverables:**
- Working GraphQL API
- GraphQL schema documentation
- Example queries

---

## **PHASE 7: WEBSOCKET (REAL-TIME)** ⏱️ 2-3 hours

### **Goal:**
Add WebSocket support for real-time updates.

### **What You'll Build:**

#### **7.1 WebSocket Manager** (1 hour)
**Files:** `app/services/websocket_manager.py`

**Features:**
```python
class WebSocketManager:
    async def connect(websocket, fleet_id, user)
    async def disconnect(websocket)
    async def broadcast_to_fleet(fleet_id, message)
    async def send_to_user(user_id, message)
    async def handle_message(websocket, message)
```

#### **7.2 WebSocket Endpoints** (1 hour)
**Files:** `app/api/v1/endpoints/websocket.py`

**Endpoints:**
- `WS /api/v1/ws/fleet/{fleet_id}/live` - Live fleet updates
- `WS /api/v1/ws/vehicle/{vehicle_id}/track` - Track specific vehicle

#### **7.3 Pub/Sub Integration** (1 hour)
**Files:** `app/services/realtime_service.py`

**Features:**
- Subscribe to Redis Pub/Sub channels
- Listen for vehicle updates from ingestion service
- Broadcast to WebSocket clients
- Handle connection lifecycle

### **Testing Phase 7:**

```python
# Test WebSocket
import websockets
import json

async def test_websocket():
    uri = f"ws://localhost:8002/api/v1/ws/fleet/fleet_delhi_jaipur/live?token={TOKEN}"

    async with websockets.connect(uri) as ws:
        for i in range(10):
            message = await ws.recv()
            data = json.loads(message)
            print(f"Received: {data}")

asyncio.run(test_websocket())
```

### **Success Criteria:**
- ✅ WebSocket connections work
- ✅ Real-time updates received
- ✅ Authentication works
- ✅ Tenant isolation works
- ✅ Handles disconnections gracefully

### **Deliverables:**
- Working WebSocket server
- Real-time updates flowing
- WebSocket tests passing

---

## **PHASE 8: INTEGRATION TESTING** ⏱️ 3-4 hours

### **Goal:**
Test complete system end-to-end.

### **What You'll Test:**

#### **8.1 End-to-End Tests** (2 hours)
```python
async def test_complete_user_journey():
    # 1. Register user
    # 2. Login
    # 3. Get fleet summary
    # 4. Get vehicles
    # 5. Get vehicle details
    # 6. Get alerts
    # 7. Get analytics
    # 8. Connect WebSocket
    # 9. Receive real-time updates
    pass
```

#### **8.2 Multi-Tenant Tests** (1 hour)
```python
async def test_tenant_isolation():
    # User A from fleet_delhi_jaipur
    # User B from fleet_mumbai_pune
    # Verify User A cannot access User B's data
    pass
```

#### **8.3 RBAC Tests** (1 hour)
```python
async def test_role_permissions():
    # FLEET_MANAGER can access everything
    # DISPATCHER can access limited data
    # DRIVER can only access own vehicle
    pass
```

### **Success Criteria:**
- ✅ All E2E tests pass
- ✅ Multi-tenant isolation verified
- ✅ RBAC verified
- ✅ Performance acceptable (< 500ms p95)
- ✅ No memory leaks
- ✅ Handles errors gracefully

### **Deliverables:**
- Complete E2E test suite
- Performance benchmarks
- Load testing results

---

## 🎯 **WHAT TO IMPLEMENT FIRST**

### **START HERE: PHASE 1 - FOUNDATION**

**Why Phase 1 First?**
1. ✅ Everything depends on it
2. ✅ Can't test anything without database/Redis
3. ✅ Establishes patterns for entire project
4. ✅ Quick wins (see connections working)

### **Phase 1 Step-by-Step:**

#### **Step 1: Create Project Structure** (30 min)
```bash
cd /Users/khushalrathore/Desktop/fleet_monitor_system
mkdir -p services/serving
cd services/serving

# Create directory structure
mkdir -p app/{api/v1/endpoints,core,models,repositories,services,middleware,graphql,utils}
mkdir -p scripts tests

# Create __init__.py files
touch app/__init__.py
touch app/api/__init__.py
touch app/api/v1/__init__.py
touch app/api/v1/endpoints/__init__.py
touch app/core/__init__.py
touch app/models/__init__.py
touch app/repositories/__init__.py
touch app/services/__init__.py
touch app/middleware/__init__.py
touch app/graphql/__init__.py
touch app/utils/__init__.py
touch tests/__init__.py

# Create main files
touch app/main.py
touch app/config.py
touch app/api/deps.py
```

#### **Step 2: Install Dependencies** (15 min)
```bash
# Create requirements.txt (already defined above)
# Install in virtual environment
source ../../project_venv/bin/activate
pip install -r requirements.txt
```

#### **Step 3: Configuration** (30 min)
Create `app/config.py` and `.env`

**Test:**
```bash
python -c "from app.config import settings; print(settings.DATABASE_URL)"
```

#### **Step 4: Database Connection** (45 min)
Create `app/core/database.py`

**Test immediately:**
```bash
python -c "from app.core.database import get_db_pool; import asyncio; asyncio.run(get_db_pool())"
```

#### **Step 5: Redis Connection** (30 min)
Create `app/core/redis.py`

**Test immediately:**
```bash
python -c "from app.core.redis import get_redis; import asyncio; asyncio.run(get_redis())"
```

#### **Step 6: PostGIS Setup** (45 min)
Create `scripts/init_db.py`

**Run:**
```bash
python scripts/init_db.py
```

**Verify:**
```bash
psql -U fleet_user -d fleet_monitor -c "SELECT PostGIS_Version();"
```

#### **Step 7: Pydantic Models** (1 hour)
Create all model files

**Test:**
```python
from app.models.auth import LoginRequest
login = LoginRequest(email="test@example.com", password="Pass123!")
print(login.email)
```

### **After Phase 1:**
- ✅ Run all Phase 1 tests
- ✅ Verify all connections work
- ✅ Commit to git
- ✅ **THEN** move to Phase 2

---

## 📊 **SUMMARY**

**Total Estimated Time:** 27-35 hours

**Critical Path:**
1. Phase 1 (Foundation) - **MUST DO FIRST**
2. Phase 2 (Data Access) - **MUST DO SECOND**
3. Phase 3 (Business Logic) - **MUST DO THIRD**
4. Phase 4 (Auth & Security) - **MUST DO FOURTH**
5. Phase 5 (REST API) - **MUST DO FIFTH**
6. Phase 6 (GraphQL) - **OPTIONAL** (can skip if time-constrained)
7. Phase 7 (WebSocket) - **OPTIONAL** (can skip if time-constrained)
8. Phase 8 (Integration) - **RECOMMENDED** (at least basic E2E tests)

**Minimum Viable Product (MVP):**
- Phases 1-5 + Basic Phase 8 = **20-25 hours**
- This gives you a fully functional REST API with authentication

**Full Feature Set:**
- All Phases 1-8 = **27-35 hours**
- This gives you REST + GraphQL + WebSocket + Complete testing

---

## ✅ **READY TO START?**

**When you're ready, say "Start Phase 1" and I'll create:**
1. Complete project structure
2. requirements.txt
3. config.py
4. database.py
5. redis.py
6. init_db.py
7. All Pydantic models

**Then you'll test each component before moving to Phase 2!** 🚀

