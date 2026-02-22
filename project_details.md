Good thinking. You're identifying the most important architectural principle before writing a line of code — **separation of concerns at the deployment level, not just the code level.**

Let me give you the complete design with this principle baked in from the start.

---

## The Core Architectural Principle

The system has two fundamentally different jobs with different reliability requirements:

**Data accumulation** — receive telemetry, store it durably. Must never go down. If this dies, you're blind to your entire fleet.

**Data serving** — answer queries, push dashboards, evaluate alerts. Can tolerate brief downtime. If this dies, operators are inconvenienced but data is still being captured.

These two jobs should be **independently deployable and independently failable.** A crash in your dashboard API should have zero effect on telemetry ingestion. A bad deployment of your analytics service should not take down your ingestion pipeline.

This is the architectural decision that changes everything about how you structure the system.

---

## The Architecture: Three Independent Services

```
┌─────────────────────────────────────────────────────────────────────┐
│                         PRODUCERS                                   │
│                  Simulated GPS Vehicles                             │
│              (1000 vehicles, POST every 5 seconds)                  │
└──────────────────────────┬──────────────────────────────────────────┘
                           │
                           │ HTTP POST /telemetry
                           │ (fire and forget from vehicle perspective)
                           ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    SERVICE 1: INGESTION SERVICE                     │
│                    ┌─────────────────────────┐                      │
│                    │      FastAPI App         │                      │
│                    │  - validate payload      │                      │
│                    │  - check vehicle auth    │                      │
│                    │  - circuit breaker       │                      │
│                    │  - enqueue to ARQ        │                      │
│                    │  - return 202            │                      │
│                    └──────────┬──────────────┘                      │
│                               │                                     │
│                    ┌──────────▼──────────────┐                      │
│                    │      ARQ Workers         │                      │
│                    │  - write to TimescaleDB  │                      │
│                    │  - update Redis state    │                      │
│                    │  - evaluate alerts       │                      │
│                    │  - publish to pub/sub    │                      │
│                    └─────────────────────────┘                      │
│                                                                     │
│  THIS SERVICE OWNS DATA ACCUMULATION. NOTHING ELSE TOUCHES IT.     │
└──────────┬────────────────────────────┬────────────────────────────┘
           │                            │
           │ writes                     │ writes + publishes
           ▼                            ▼
┌──────────────────────┐    ┌───────────────────────────┐
│    TimescaleDB        │    │          Redis             │
│                      │    │                           │
│  - telemetry         │    │  - vehicle:{id}:state     │
│    (hypertable)      │    │  - arq:queue              │
│  - vehicles          │    │  - alert dedup keys       │
│  - fleets            │    │  - pub/sub channels       │
│  - organizations     │    │  - auth tokens            │
│  - alerts            │    │                           │
│  - audit_logs        │    │                           │
└──────────┬───────────┘    └──────────────┬────────────┘
           │                               │
           │ reads                         │ reads + subscribes
           ▼                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│                   SERVICE 2: SERVING SERVICE                        │
│                    ┌─────────────────────────┐                      │
│                    │      FastAPI App         │                      │
│                    │                         │                      │
│                    │  REST endpoints:         │                      │
│                    │  GET /fleet/live         │← reads Redis         │
│                    │  GET /vehicle/history    │← reads TimescaleDB   │
│                    │  GET /alerts             │← reads TimescaleDB   │
│                    │  GET /analytics          │← reads aggregates    │
│                    │                         │                      │
│                    │  WebSocket endpoints:    │                      │
│                    │  WS /fleet/stream        │← Redis pub/sub       │
│                    └─────────────────────────┘                      │
│                                                                     │
│  IF THIS DIES: operators lose dashboard. Data still accumulates.   │
└─────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────┐
│                   SERVICE 3: AUTH SERVICE                           │
│                    ┌─────────────────────────┐                      │
│                    │      FastAPI App         │                      │
│                    │                         │                      │
│                    │  POST /auth/token        │                      │
│                    │  POST /auth/refresh      │                      │
│                    │  POST /auth/register     │                      │
│                    │  POST /vehicles/register │                      │
│                    └─────────────────────────┘                      │
│                                                                     │
│  IF THIS DIES: no new logins. Existing sessions continue working.  │
│  Ingestion and accumulation unaffected.                            │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Why Three Services and Not One

Most beginners build one FastAPI app with all routes. It works until it doesn't — a memory leak in the WebSocket handler takes down ingestion. A slow analytics query blocks the event loop for every other request. A bad deployment of a new dashboard feature takes the entire system offline.

Three services means three independent failure domains.

```
Ingestion dies    → operators lose live dashboard
                  → data accumulation stops ← THIS IS THE CRISIS
                  
Serving dies      → operators lose live dashboard
                  → data still accumulates safely ← MANAGEABLE
                  
Auth dies         → no new logins
                  → existing JWT tokens still valid for their lifetime
                  → ingestion unaffected (vehicles use API keys, not JWT)
                  → data still accumulates safely ← MANAGEABLE
```

Vehicles authenticate with API keys checked against Redis cache — not JWT, not the auth service. This means the auth service going down has zero effect on data accumulation. This is a deliberate design decision.

---

## Serving Layer Architecture (Detailed)

### **Overview**

The Serving Service is the **read-side API** that provides data access to operators, dashboards, and external integrations. It implements a **layered architecture** with clear separation of concerns.

### **Technology Stack**

- **Web Framework:** FastAPI
- **GraphQL:** Strawberry GraphQL (for efficient multi-resource queries)
- **Database:** PostgreSQL with TimescaleDB + PostGIS extensions
- **Cache:** Redis (with TTL-based caching strategy)
- **Authentication:** JWT with refresh tokens
- **Authorization:** RBAC with 4 roles
- **Real-time:** WebSocket + Redis Pub/Sub
- **Testing:** pytest + pytest-asyncio

### **Layered Architecture**

```
┌─────────────────────────────────────────────────────────────────────┐
│                        API LAYER                                    │
│  ┌────────────┐  ┌────────────┐  ┌────────────┐                    │
│  │   REST     │  │ WebSocket  │  │  GraphQL   │                    │
│  │ Endpoints  │  │  Server    │  │   API      │                    │
│  └────────────┘  └────────────┘  └────────────┘                    │
└──────────────────────────┬──────────────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────────────┐
│                    MIDDLEWARE LAYER                                 │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ │
│  │   Auth   │ │   Rate   │ │  Tenant  │ │ Logging  │ │  Error   │ │
│  │          │ │  Limit   │ │ Isolation│ │          │ │ Handler  │ │
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘ └──────────┘ │
└──────────────────────────┬──────────────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────────────┐
│                  BUSINESS LOGIC LAYER                               │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ │
│  │  Query   │ │Analytics │ │Geospatial│ │ Dispatch │ │  Cache   │ │
│  │ Service  │ │ Service  │ │ Service  │ │ Service  │ │ Service  │ │
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘ └──────────┘ │
│  ┌──────────┐ ┌──────────┐                                         │
│  │   Auth   │ │Real-time │                                         │
│  │ Service  │ │ Service  │                                         │
│  └──────────┘ └──────────┘                                         │
└──────────────────────────┬──────────────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────────────┐
│                   DATA ACCESS LAYER                                 │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ │
│  │   User   │ │ Vehicle  │ │  Fleet   │ │  Alert   │ │Telemetry │ │
│  │   Repo   │ │   Repo   │ │   Repo   │ │   Repo   │ │   Repo   │ │
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘ └──────────┘ │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐                           │
│  │Geospatial│ │  Driver  │ │Assignment│                           │
│  │   Repo   │ │   Repo   │ │   Repo   │                           │
│  └──────────┘ └──────────┘ └──────────┘                           │
└──────────────────────────┬──────────────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────────────┐
│                      DATABASE LAYER                                 │
│  ┌────────────────────────┐  ┌────────────────────────┐            │
│  │   PostgreSQL +         │  │        Redis           │            │
│  │   TimescaleDB +        │  │                        │            │
│  │   PostGIS              │  │  - Cache               │            │
│  │                        │  │  - Pub/Sub             │            │
│  │  - Users               │  │  - Rate limiting       │            │
│  │  - Vehicles            │  │  - Session storage     │            │
│  │  - Telemetry           │  │                        │            │
│  │  - Alerts              │  └────────────────────────┘            │
│  │  - Drivers             │                                        │
│  │  - Assignments         │                                        │
│  └────────────────────────┘                                        │
└─────────────────────────────────────────────────────────────────────┘
```

### **RBAC (Role-Based Access Control)**

**4 Roles:**

1. **SUPER_ADMIN** - Platform owner (full access to all tenants)
2. **FLEET_MANAGER** - Company owner (full access to their fleet)
3. **DISPATCHER** - Operations staff (limited operational access)
4. **DRIVER** - Vehicle driver (access to own vehicle only)

**Permission Model:**

| Permission | SUPER_ADMIN | FLEET_MANAGER | DISPATCHER | DRIVER |
|------------|-------------|---------------|------------|--------|
| VEHICLES_READ | ✅ All | ✅ Own fleet | ✅ Own fleet | ✅ Own vehicle |
| VEHICLES_WRITE | ✅ | ✅ | ❌ | ❌ |
| FLEET_READ | ✅ All | ✅ Own | ✅ Own | ❌ |
| ALERTS_READ | ✅ All | ✅ Own fleet | ✅ Own fleet | ✅ Own vehicle |
| ALERTS_ACKNOWLEDGE | ✅ | ✅ | ✅ | ❌ |
| ANALYTICS_READ | ✅ All | ✅ Own fleet | ❌ | ❌ |
| DRIVER_READ | ✅ All | ✅ Own fleet | ✅ Own fleet | ✅ Self |
| ADMIN_USERS | ✅ | ❌ | ❌ | ❌ |

### **Smart Dispatch Logic**

The dispatch service combines **geospatial queries** with **business rules** to find the best vehicle for a delivery:

**Filters Applied:**
1. **Location** - Find vehicles within radius (PostGIS)
2. **Availability** - Vehicle not already assigned
3. **Capacity** - Can carry the required weight
4. **Current Load** - Has available space
5. **Vehicle Type** - Suitable for item (e.g., refrigerated for perishables)
6. **Driver Status** - Driver is on duty
7. **Driver Rating** - High rating for urgent deliveries
8. **Fuel Level** - Sufficient fuel for delivery

**Ranking Algorithm:**
- Distance score (40 points max) - Closer is better
- Driver rating score (30 points max) - Higher rating is better
- Capacity score (20 points max) - More available capacity is better
- Fuel score (10 points max) - Higher fuel level is better

**Returns:** Top 3 best matches with match scores

### **PostGIS Integration**

**Purpose:** High-performance geospatial queries (100x faster than simple math)

**Setup:**
```sql
-- Enable PostGIS extension
CREATE EXTENSION IF NOT EXISTS postgis;

-- Add geography column
ALTER TABLE vehicle_telemetry
ADD COLUMN location_point geography(POINT, 4326);

-- Create spatial index (CRITICAL for performance)
CREATE INDEX idx_telemetry_location_point
ON vehicle_telemetry USING GIST (location_point);
```

**Query Example:**
```sql
-- Find vehicles within 5 km
SELECT vehicle_id,
       ST_Distance(location_point,
                   ST_SetSRID(ST_MakePoint(77.1025, 28.7041), 4326)::geography
       ) / 1000 AS distance_km
FROM vehicle_telemetry
WHERE ST_DWithin(location_point,
                 ST_SetSRID(ST_MakePoint(77.1025, 28.7041), 4326)::geography,
                 5000)  -- 5 km in meters
ORDER BY distance_km;
```

**Performance:**
- Without PostGIS: 2-3 seconds (full table scan)
- With PostGIS + Index: 10-50 milliseconds (spatial index)

### **Caching Strategy**

**Cache TTL (Time-To-Live):**
- Vehicle location: 30 seconds
- Fleet summary: 60 seconds
- Query results: 2 minutes
- Analytics: 5 minutes

**Cache Invalidation:**
- On vehicle update: Invalidate vehicle cache
- On fleet update: Invalidate fleet cache
- On alert creation: Invalidate alert cache

**Cache Keys:**
```
vehicle:{vehicle_id}:location
fleet:{fleet_id}:summary
query:{query_hash}
analytics:{fleet_id}:{period}
```

### **GraphQL API**

**Purpose:** Efficient multi-resource queries (reduce API calls)

**Example Query:**
```graphql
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
    driver {
      name
      rating
    }
  }
}
```

**Benefits:**
- Single request instead of 4 separate REST calls
- Client specifies exactly what data it needs
- Reduces over-fetching and under-fetching

### **WebSocket Real-time Updates**

**Endpoints:**
- `WS /api/v1/ws/fleet/{fleet_id}/live` - Live fleet updates
- `WS /api/v1/ws/vehicle/{vehicle_id}/track` - Track specific vehicle

**Flow:**
1. Client connects to WebSocket with JWT token
2. Server validates token and tenant
3. Server subscribes to Redis Pub/Sub channel
4. Ingestion service publishes vehicle updates to Redis
5. Serving service receives updates and broadcasts to WebSocket clients
6. Client receives real-time updates

**Message Format:**
```json
{
  "type": "vehicle_update",
  "vehicle_id": "VH-0001",
  "timestamp": "2024-01-15T10:30:00Z",
  "data": {
    "latitude": 28.7041,
    "longitude": 77.1025,
    "speed_kmh": 45.5,
    "fuel_pct": 75.0
  }
}
```

---

## Complete Data Model

### PostgreSQL / TimescaleDB Schema

```sql
-- ENTITY TABLES (regular PostgreSQL)

CREATE TABLE organizations (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            TEXT NOT NULL,
    api_key_hash    TEXT NOT NULL,  -- hashed org-level API key
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE fleets (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    org_id          UUID NOT NULL REFERENCES organizations(id),
    name            TEXT NOT NULL,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE vehicles (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    fleet_id            UUID NOT NULL REFERENCES fleets(id),
    registration_number TEXT UNIQUE NOT NULL,
    api_key_hash        TEXT NOT NULL,  -- each vehicle has its own key
    model               TEXT,
    is_active           BOOLEAN DEFAULT TRUE,
    created_at          TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE users (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    org_id          UUID NOT NULL REFERENCES organizations(id),
    email           TEXT UNIQUE NOT NULL,
    password_hash   TEXT NOT NULL,
    role            TEXT NOT NULL DEFAULT 'operator',  -- operator, admin, super_admin, fleet_manager, dispatcher, driver
    tenant_id       TEXT,  -- fleet_id for multi-tenancy (NULL for super_admin)
    full_name       TEXT NOT NULL,
    is_active       BOOLEAN DEFAULT TRUE,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_users_email ON users(email);
CREATE INDEX idx_users_tenant ON users(tenant_id);

-- REFRESH TOKENS (for JWT authentication)

CREATE TABLE refresh_tokens (
    token_id        UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash      TEXT NOT NULL,
    expires_at      TIMESTAMPTZ NOT NULL,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_refresh_tokens_user ON refresh_tokens(user_id);

-- DRIVERS TABLE (for dispatch logic)

CREATE TABLE drivers (
    driver_id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name                TEXT NOT NULL,
    phone               TEXT,
    email               TEXT,
    fleet_id            TEXT NOT NULL,
    current_vehicle_id  TEXT,
    status              TEXT DEFAULT 'off_duty',  -- 'on_duty', 'off_duty', 'on_break'
    rating              NUMERIC(3,2) DEFAULT 5.0,  -- 0.00 to 5.00
    total_deliveries    INTEGER DEFAULT 0,
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_drivers_fleet ON drivers(fleet_id);
CREATE INDEX idx_drivers_vehicle ON drivers(current_vehicle_id);

-- VEHICLE ASSIGNMENTS (for dispatch tracking)

CREATE TABLE vehicle_assignments (
    assignment_id       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vehicle_id          TEXT NOT NULL,
    driver_id           UUID NOT NULL REFERENCES drivers(driver_id),
    status              TEXT DEFAULT 'pending',  -- 'pending', 'in_progress', 'completed', 'cancelled'
    pickup_location     JSONB,
    delivery_location   JSONB,
    item_type           TEXT,
    item_weight_kg      NUMERIC(10,2),
    assigned_at         TIMESTAMPTZ DEFAULT NOW(),
    completed_at        TIMESTAMPTZ
);

CREATE INDEX idx_assignments_vehicle ON vehicle_assignments(vehicle_id);
CREATE INDEX idx_assignments_driver ON vehicle_assignments(driver_id);
CREATE INDEX idx_assignments_status ON vehicle_assignments(status);

-- VEHICLE METADATA EXTENSIONS (for dispatch logic)

ALTER TABLE vehicles ADD COLUMN IF NOT EXISTS vehicle_type TEXT;  -- 'truck', 'van', 'refrigerated_truck', 'flatbed'
ALTER TABLE vehicles ADD COLUMN IF NOT EXISTS max_capacity_kg NUMERIC(10,2);
ALTER TABLE vehicles ADD COLUMN IF NOT EXISTS has_refrigeration BOOLEAN DEFAULT FALSE;

-- ALERTS TABLE (regular PostgreSQL — queried relationally)

CREATE TABLE alerts (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vehicle_id      UUID NOT NULL REFERENCES vehicles(id),
    alert_type      TEXT NOT NULL,   -- engine_overheat, low_fuel, speeding
    severity        TEXT NOT NULL,   -- critical, warning, info
    triggered_at    TIMESTAMPTZ NOT NULL,
    resolved_at     TIMESTAMPTZ,
    trigger_value   NUMERIC,
    threshold_value NUMERIC,
    acknowledged    BOOLEAN DEFAULT FALSE
);

-- AUDIT LOG (append-only, never updated)

CREATE TABLE audit_logs (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    entity_type TEXT NOT NULL,   -- vehicle, fleet, user
    entity_id   UUID NOT NULL,
    action      TEXT NOT NULL,   -- created, deactivated, login
    actor_id    UUID,            -- user who performed action
    metadata    JSONB,
    created_at  TIMESTAMPTZ DEFAULT NOW()
);

-- TIME-SERIES TABLE (TimescaleDB hypertable)

CREATE TABLE telemetry (
    time            TIMESTAMPTZ NOT NULL,
    vehicle_id      UUID NOT NULL,
    lat             NUMERIC(10, 7) NOT NULL,
    lng             NUMERIC(10, 7) NOT NULL,
    speed_kmh       NUMERIC(6, 2),
    fuel_pct        NUMERIC(5, 2),
    engine_temp     NUMERIC(6, 2),
    engine_on       BOOLEAN,
    battery_v       NUMERIC(5, 2),
    odometer_km     NUMERIC(10, 2),
    CONSTRAINT telemetry_vehicle_time_unique UNIQUE (vehicle_id, time)
);

-- convert to hypertable
SELECT create_hypertable('telemetry', 'time', chunk_time_interval => INTERVAL '1 day');

-- indexes
CREATE INDEX ON telemetry (vehicle_id, time DESC);
CREATE INDEX ON telemetry (time DESC);  -- fleet-wide time range queries

-- POSTGIS EXTENSION (for geospatial queries)

-- Enable PostGIS extension
CREATE EXTENSION IF NOT EXISTS postgis;

-- Add geography column for efficient spatial queries
ALTER TABLE telemetry ADD COLUMN IF NOT EXISTS location_point geography(POINT, 4326);

-- Create spatial index (CRITICAL for performance - 100x faster than simple math)
CREATE INDEX idx_telemetry_location_point ON telemetry USING GIST (location_point);

-- Update existing data (convert lat/lng to geography point)
UPDATE telemetry
SET location_point = ST_SetSRID(ST_MakePoint(lng, lat), 4326)::geography
WHERE location_point IS NULL;

-- CONTINUOUS AGGREGATES (pre-computed hourly rollups)

CREATE MATERIALIZED VIEW telemetry_hourly
WITH (timescaledb.continuous) AS
SELECT
    time_bucket('1 hour', time) AS bucket,
    vehicle_id,
    AVG(speed_kmh)              AS avg_speed_kmh,
    MAX(speed_kmh)              AS max_speed_kmh,
    AVG(fuel_pct)               AS avg_fuel_pct,
    MIN(fuel_pct)               AS min_fuel_pct,
    AVG(engine_temp)            AS avg_engine_temp,
    MAX(engine_temp)            AS max_engine_temp,
    COUNT(*)                    AS reading_count,
    SUM(CASE WHEN engine_on THEN 1 ELSE 0 END) AS engine_on_count
FROM telemetry
GROUP BY bucket, vehicle_id;

-- refresh policy: keep hourly aggregate up to date
SELECT add_continuous_aggregate_policy('telemetry_hourly',
    start_offset => INTERVAL '2 hours',
    end_offset   => INTERVAL '1 minute',
    schedule_interval => INTERVAL '1 minute'
);
```

### Redis Key Design

```
# Vehicle live state
KEY:   vehicle:{vehicle_id}:state
TYPE:  Hash
TTL:   30 seconds
FIELDS: lat, lng, speed_kmh, fuel_pct, engine_temp, engine_on, timestamp

# Vehicle auth cache (avoid DB hit on every telemetry message)
KEY:   vehicle:auth:{api_key_hash}
TYPE:  String (vehicle_id as value)
TTL:   5 minutes

# Alert deduplication
KEY:   alert:{vehicle_id}:{alert_type}
TYPE:  String
TTL:   5 minutes (configurable per alert type)

# JWT refresh token tracking
KEY:   auth:refresh:{token_hash}
TYPE:  Hash
TTL:   7 days
FIELDS: user_id, issued_at, rotated (bool)

# Queue health metrics
KEY:   metrics:ingestion
TYPE:  Hash
TTL:   none
FIELDS: queue_depth, last_processed, workers_active, memory_used_mb

# Pub/Sub channels (no persistence, ephemeral)
CHANNEL: fleet:{fleet_id}:telemetry     → live telemetry updates
CHANNEL: fleet:{fleet_id}:alerts        → alert events
CHANNEL: system:health                  → worker heartbeats
```

---

## Complete File Structure

```
fleet-monitor/
│
├── docker-compose.yml
├── .env
├── .env.example
├── .gitignore
├── requirements.txt
│
├── shared/                          # shared across all services
│   ├── __init__.py
│   ├── config.py                    # pydantic-settings, reads .env
│   ├── database.py                  # async SQLAlchemy engine + session factory
│   ├── redis_client.py              # Redis connection factory
│   └── models/                      # SQLAlchemy ORM models
│       ├── __init__.py
│       ├── organization.py
│       ├── fleet.py
│       ├── vehicle.py
│       ├── user.py
│       ├── telemetry.py
│       ├── alert.py
│       └── audit_log.py
│
├── ingestion/                       # SERVICE 1 — data accumulation
│   ├── main.py                      # FastAPI app, lifespan, routers
│   ├── api/
│   │   └── telemetry.py             # POST /telemetry endpoint
│   ├── workers/
│   │   ├── settings.py              # ARQ WorkerSettings
│   │   └── telemetry_worker.py      # job function: DB write + Redis update
│   ├── services/
│   │   ├── auth_service.py          # vehicle API key validation + Redis cache
│   │   ├── telemetry_service.py     # DB write logic
│   │   ├── live_state_service.py    # Redis hash update logic
│   │   └── alert_service.py         # alert rule evaluation + dedup
│   └── schemas/
│       └── telemetry.py             # Pydantic input schema + validators
│
├── serving/                         # SERVICE 2 — data serving
│   ├── main.py                      # FastAPI app, lifespan, routers
│   ├── api/
│   │   ├── fleet.py                 # GET /fleet/{id}/live
│   │   ├── vehicle.py               # GET /vehicle/{id}/history
│   │   ├── analytics.py             # GET /analytics/fleet/{id}
│   │   ├── alerts.py                # GET /alerts, PATCH /alerts/{id}
│   │   └── websocket.py             # WS /fleet/{id}/stream
│   ├── services/
│   │   ├── live_state_service.py    # reads Redis vehicle state
│   │   ├── history_service.py       # queries TimescaleDB aggregates
│   │   ├── analytics_service.py     # complex analytics queries
│   │   └── websocket_service.py     # Redis pub/sub → WebSocket fan-out
│   └── schemas/
│       ├── fleet.py
│       ├── vehicle.py
│       └── analytics.py
│
├── auth/                            # SERVICE 3 — authentication
│   ├── main.py
│   ├── api/
│   │   ├── token.py                 # POST /auth/token, POST /auth/refresh
│   │   └── vehicles.py             # POST /vehicles/register
│   ├── services/
│   │   ├── jwt_service.py           # sign, verify, rotate tokens
│   │   └── user_service.py          # user creation, password hashing
│   └── schemas/
│       └── auth.py
│
├── alembic/                         # database migrations
│   ├── env.py
│   └── versions/
│
└── scripts/
    ├── simulate_vehicles.py         # load simulator
    ├── seed_data.py                 # create test org, fleet, vehicles
    └── health_check.py              # verify all services running
```

---

## API Contract — Complete

### Ingestion Service (port 8001)

```
POST /telemetry
  Auth:     X-Vehicle-Key header
  Request:  TelemetryPayload
  Response: 202 { "queued": true }
  Errors:   401, 422, 503

GET /health
  Response: { queue_depth, memory_pct, workers_active, status }
```

### Serving Service (port 8002)

```
GET  /fleet/{fleet_id}/live
     Auth: JWT
     Response: { vehicles: [{ vehicle_id, lat, lng, speed, status, last_seen }] }

GET  /vehicle/{vehicle_id}/history
     Auth: JWT
     Query: from, to, interval=(hour|day)
     Response: { summaries: [{ bucket, avg_speed, avg_fuel, max_temp }] }

GET  /analytics/fleet/{fleet_id}
     Auth: JWT
     Query: from, to
     Response: { total_distance, active_hours, alert_count, avg_speed }

GET  /alerts
     Auth: JWT
     Query: fleet_id, severity, resolved=(true|false), limit, offset
     Response: { alerts: [...], total }

PATCH /alerts/{alert_id}
     Auth: JWT
     Request: { acknowledged: true }
     Response: 200

WS   /fleet/{fleet_id}/stream
     Auth: ?token= query param (JWT)
     Protocol: server pushes on every telemetry event for fleet
     Message:  { vehicle_id, lat, lng, speed_kmh, timestamp }
```

### Auth Service (port 8003)

```
POST /auth/token
     Request:  { email, password }
     Response: { access_token, refresh_token, expires_in }

POST /auth/refresh
     Request:  { refresh_token }
     Response: { access_token, expires_in }

POST /vehicles/register
     Auth: JWT (admin role)
     Request:  { registration_number, fleet_id, model }
     Response: { vehicle_id, api_key }  ← api_key shown once, never again
```

---

## The Isolation Guarantee — How It Works in Practice

Here is the exact failure isolation matrix:

```
What fails              Ingestion  Live Dashboard  Analytics  Auth
──────────────────────────────────────────────────────────────────
Serving service down    ✓ works    ✗ unavailable   ✗          ✓
Auth service down       ✓ works    ✓ works*        ✓ works*   ✗
TimescaleDB slow        ~ delayed  ✓ works         ✗ slow     ✓
Redis restart           ~ 30s gap  ✗ 30s outage    ✓ works    ~
Worker crash            ~ delayed  ~ stale 30s     ✓ works    ✓
Ingestion down          ✗          ✗ data freezes  ✓ history  ✓

* existing JWT tokens remain valid during auth outage
~ degraded but not fully down
```

The ingestion service is your most critical component and it has the fewest dependencies — just Redis and TimescaleDB. It doesn't call the auth service, doesn't call the serving service, doesn't depend on anything optional. Vehicles authenticate via API key checked against Redis cache. If Redis is down, ingestion fails loudly with 503 and vehicles retry. TimescaleDB going down stops writes but the circuit breaker and retry logic contain the damage.

---

## Architecture Decision Record — Final

**ADR 001 — Three service separation**
Ingestion, serving, and auth are independent deployable services. A failure in serving or auth has zero effect on data accumulation.

**ADR 002 — Vehicle auth via API key + Redis cache**
Vehicles don't use JWT. JWT requires the auth service. API keys checked against Redis cache means ingestion has no runtime dependency on the auth service or PostgreSQL for the hot path.

**ADR 003 — ARQ over RabbitMQ**
Failure modes are within practical handling range for this domain. Telemetry loss impact is one missing row per dropped message. Operational simplicity outweighs RabbitMQ's stronger durability guarantees.

**ADR 004 — Redis live state with 30s TTL**
Live dashboard reads Redis, not TimescaleDB. Sub-millisecond reads. Serving service failure doesn't affect this state — workers write it directly. Dashboard just can't read it until serving recovers.

**ADR 005 — TimescaleDB continuous aggregates**
Analytics queries hit pre-computed hourly rollups, not raw telemetry rows. A serving service restart doesn't affect aggregate computation — TimescaleDB runs the refresh policy internally.

**ADR 006 — Pub/Sub for WebSocket fan-out**
Workers publish to Redis channels. WebSocket handler in serving service subscribes. If serving dies, the channel still receives messages from workers — they just have no subscribers temporarily. When serving restarts, it resubscribes and resumes. No message replay needed for WebSocket — clients expect live updates, not historical replay.

---

This is your complete system design. The architecture ensures that data accumulation is the most isolated, most protected, and simplest component in the system. Everything else can fail gracefully around it. Start building in this order — ingestion service first, get data flowing and storing, then build serving on top of data that's already there.