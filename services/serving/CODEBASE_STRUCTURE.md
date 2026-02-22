# Serving Layer – Codebase Structure

This document describes the **actual** layout of the serving service and which files are part of the supported codebase. Use it for onboarding and systematic development.

---

## Architecture Overview

The serving layer is a **FastAPI** read-side API with:

- **Layers:** API → (optional ServiceContainer) → Domains (repository + service) → DB/Redis  
- **Security:** JWT (AuthMiddleware) + RBAC (permissions) + tenant isolation  
- **Data:** PostgreSQL (asyncpg) + Redis; domain logic lives in `app/domains/*`

---

## Directory Map (Correct / Keep)

### Root

| File / Dir      | Purpose |
|-----------------|--------|
| `app/`          | Application package (see below) |
| `tests/`        | Pytest tests (test_api, test_core, test_services) |
| `scripts/`      | DB init, seed, cleanup scripts |
| `config.py`     | **Not at root** – lives under `app/config.py` |
| `requirements.txt` | Python dependencies |
| `pytest.ini`    | Pytest configuration |
| `.env.example`  | Env template (if present) |

Phase/refactor docs at root (`PHASE*.md`, `REFACTORING_COMPLETE.md`) are historical; you can move them to `docs/serving/` to keep root clean.

---

### `app/` – Application Package

| Path | Purpose |
|------|--------|
| `app/__init__.py` | Package marker (if present) |
| `app/main.py` | FastAPI app, lifespan, middleware, routes, health |
| `app/config.py` | Pydantic Settings (DB, Redis, JWT, CORS, etc.) |

---

### `app/api/` – API Layer

| Path | Purpose |
|------|--------|
| `app/api/deps.py` | Dependencies: `get_user`, `get_db_connection`, `get_redis_client`, `RequestContext`, `check_permission`, pagination/filter params |
| `app/api/v1/__init__.py` | Package marker |
| `app/api/v1/router.py` | Mounts all v1 endpoint routers (auth, vehicles, fleets, alerts, geospatial, analytics, dispatch) |
| `app/api/v1/endpoints/__init__.py` | Package marker |
| `app/api/v1/endpoints/auth.py` | Register, login, refresh, logout, me, verify |
| `app/api/v1/endpoints/vehicles.py` | List, get, location/latest, location/history, telemetry, statistics |
| `app/api/v1/endpoints/fleets.py` | List fleets, get fleet, summary, statistics |
| `app/api/v1/endpoints/alerts.py` | List, get, acknowledge, vehicle alerts, stats |
| `app/api/v1/endpoints/analytics.py` | Fleet overview, fuel, drivers, heatmap |
| `app/api/v1/endpoints/geospatial.py` | Nearby, geofence check, route |
| `app/api/v1/endpoints/dispatch.py` | Find available vehicles, assign vehicle, list assignments |

---

### `app/core/` – Core Utilities

| Path | Purpose |
|------|--------|
| `app/core/security.py` | JWT create/verify, password hash/verify, token extraction |
| `app/core/permissions.py` | RBAC: Role, Permission, `has_permission`, `get_role_permissions` |
| `app/core/database.py` | AsyncPG pool: `get_db_pool`, `get_db_connection` (generator), health, close |
| `app/core/redis.py` | Redis client: `get_redis`, health, close |

---

### `app/middleware/` – Middleware Layer

| Path | Purpose |
|------|--------|
| `app/middleware/__init__.py` | Exposes Auth, RateLimit, TenantIsolation, ErrorHandler, RequestLogging |
| `app/middleware/auth.py` | JWT validation, public routes, injects `request.state.user` |
| `app/middleware/rate_limit.py` | **Canonical** rate limiting (used by `__init__.py`) |
| `app/middleware/tenant_isolation.py` | Tenant from JWT, exempt routes, fleet_id checks |
| `app/middleware/error_handler.py` | Global exception handling |
| `app/middleware/logging.py` | Request logging (RequestLoggingMiddleware) |

**Note:** `rate_limiting.py` is redundant (only re-exports `rate_limit`); safe to remove.

---

### `app/models/` – API / Shared Pydantic Models

Used for request/response schemas and shared types at the API boundary.

| Path | Purpose |
|------|--------|
| `app/models/common.py` | PaginationParams, PaginatedResponse, DateRangeFilter, etc. |
| `app/models/auth.py` | LoginRequest, RegisterRequest, UserResponse, etc. |
| `app/models/fleet.py` | Fleet-related API models |
| `app/models/vehicle.py` | Vehicle-related API models |
| `app/models/alert.py` | Alert-related API models |
| `app/models/analytics.py` | Analytics-related API models |
| `app/models/geospatial.py` | Geospatial-related API models |
| `app/models/dispatch.py` | Dispatch-related API models |

---

### `app/repositories/` – Base Data Access

| Path | Purpose |
|------|--------|
| `app/repositories/base.py` | BaseRepository (asyncpg), used by all domain repositories |

Domain-specific repos live under `app/domains/<domain>/repository.py`, not here.

---

### `app/domains/` – Domain-Driven Modules

Each domain typically has: **repository** (data access), **service** (business logic), **models** (domain DTOs), and optional **README**.

| Domain | Repository | Service | Role |
|--------|------------|---------|------|
| **identity** | UserRepository (users, refresh tokens) | IdentityService (register, login, refresh, logout) | Auth |
| **fleet** | FleetRepository, VehicleRepository | FleetService | Fleets & vehicles |
| **telemetry** | TelemetryRepository | TelemetryService | Location/telemetry |
| **monitoring** | AlertRepository | MonitoringService | Alerts |
| **dispatch** | DriverRepository, AssignmentRepository | DispatchService | Assignments |
| **geospatial** | GeospatialRepository | (used from API) | Nearby, geofence, route |
| **analytics** | (stub/__init__) | (used from API) | Analytics endpoints |

---

### `app/services/` – Optional DI Container

| Path | Purpose |
|------|--------|
| `app/services/__init__.py` | **ServiceContainer**: wires all domain repos and services (used by test_services, not by API routes directly) |

API endpoints use FastAPI Depends and get repos/services per request (e.g. `get_fleet_repo`, `get_identity_service` in endpoints).

---

## Tests (Correct / Keep)

| Path | Purpose |
|------|--------|
| `tests/conftest.py` | DB connection, pool, Redis fixtures |
| `tests/test_api/` | API endpoint tests (health, auth, fleets, vehicles, alerts, analytics, geospatial, dispatch) |
| `tests/test_api/conftest.py` | TestClient, auth_headers fixture |
| `tests/test_core/` | Database, Redis tests |
| `tests/test_services/` | ServiceContainer and integration flow |

---

## Scripts (Correct / Keep)

| Path | Purpose |
|------|--------|
| `scripts/init_db.py` | DB schema / PostGIS setup |
| `scripts/seed_data.py` | Seed test data |
| `scripts/cleanup_test_data.py` | Clean test data |

---

## Files to Remove (Unwanted / One-off)

These are **not** part of the supported codebase and can be removed for a clean repo:

| File | Reason |
|------|--------|
| `debug_login.py` | One-off debug script (root) |
| `debug_register.py` | One-off debug script (root) |
| `check_user_db.py` | One-off DB check script (root) |
| `test_phase5_complete.py` | Ad-hoc phase check; replaced by `tests/test_api/` |
| `verify_phase5.py` | Ad-hoc verification; replaced by pytest |
| `app/middleware/rate_limiting.py` | Redundant; re-exports `rate_limit`, which is the one used |

---

## Optional: Move to `docs/serving/`

To keep project root minimal, you can move historical docs here (no code references them):

- `PHASE1_COMPLETE.md`
- `PHASE2_COMPLETE.md`
- `PHASE4_COMPLETE.md`
- `PHASE4_QUICK_REFERENCE.md`
- `PHASE4_SUMMARY.md`
- `REFACTORING_COMPLETE.md`

Domain READMEs under `app/domains/*/README.md` are fine to keep in place.

---

## Quick Reference: Request Flow

1. **Request** → TrustedHost → CORS → ErrorHandler → RateLimit → TenantIsolation → Auth → **Router**
2. **Router** → `api/v1` → endpoint (e.g. `vehicles`, `fleets`)
3. **Endpoint** → Depends(get_db_connection, get_redis_client, check_permission, RequestContext) → domain **repository** (and optionally **service**)
4. **Repository** → BaseRepository + asyncpg → **PostgreSQL** (and optionally Redis)

---

## Summary

- **Keep:** Everything under `app/` (except `app/middleware/rate_limiting.py`), `tests/`, `scripts/`, config/requirements/pytest at root.
- **Remove:** Root-level debug/check/phase scripts and `app/middleware/rate_limiting.py`.
- **Optional:** Move phase/refactor docs to `docs/serving/` for a cleaner root.

After cleanup, the codebase is ready for systematic development aligned with this structure.
