# Fleet Monitor System - Feature Audit and Improvement Backlog

Date: 2026-02-23  
Scope: Entire repository (`ingestion`, `serving`, `api-gateway`, `frontend`, `simulator`)  
Goal: Create a codebase-grounded, execution-ready checklist to fix features one-by-one and verify end-to-end.

---

## 1) Current State Summary

### What is working end-to-end

1. Telemetry is accepted by ingestion API and enqueued.
2. ARQ worker processes jobs and writes to TimescaleDB.
3. Worker updates Redis live state (`vehicle:{vehicle_id}:state`) with TTL.
4. Worker evaluates anomaly rules and writes alerts.
5. Worker publishes telemetry/alerts to Redis Pub/Sub channels.
6. Serving realtime service subscribes and forwards Pub/Sub events to WebSocket clients.
7. Core serving REST endpoints for `vehicles`, `alerts`, and `fleet overview` are reachable with valid JWT.

### Key gaps (high-level)

1. Multiple serving endpoints are still static/mock responses.
2. Geospatial and dispatch core repositories are stubs.
3. WebSocket endpoint behavior is not secure/production-grade.
4. Frontend is data-debug oriented (raw JSON), not monitoring-operator oriented.
5. Token lifecycle UX is weak (no auto-refresh flow).
6. API Gateway routing has correctness gaps for ingestion paths.

---

## 2) Feature Coverage Matrix

Status legend:
- `WORKING`: implemented with real DB/Redis behavior
- `PARTIAL`: implemented but with correctness/UX/security/perf gaps
- `MOCK/STUB`: placeholder/static behavior

### Ingestion Layer

| Feature | Status | Evidence |
|---|---|---|
| POST telemetry enqueue | WORKING | `services/ingestion/app/api/telemetry.py` |
| ARQ worker processing | WORKING | `services/ingestion/app/workers/telemetry_worker.py` |
| TimescaleDB telemetry write | WORKING | `services/ingestion/app/services/telemetry_service.py` |
| Redis live state update | WORKING | `services/ingestion/app/services/live_state_service.py` |
| Alert generation + dedup | WORKING | `services/ingestion/app/services/alert_service.py` |
| Pub/Sub publish | WORKING | `services/ingestion/app/services/pubsub_service.py` |
| `/health` dependency report | WORKING | `services/ingestion/app/main.py` |
| `/` root health response | PARTIAL (500 bug) | `services/ingestion/app/main.py:74` + `services/ingestion/app/models.py` |

### Serving Layer (REST/GraphQL/WebSocket)

| Feature | Status | Evidence |
|---|---|---|
| Auth login/register/refresh/logout/me | WORKING | `services/serving/app/api/v1/endpoints/auth.py` |
| Vehicles list/detail/location/history/telemetry | WORKING/PARTIAL | `services/serving/app/api/v1/endpoints/vehicles.py` |
| Vehicle statistics endpoint | MOCK/STUB | `services/serving/app/api/v1/endpoints/vehicles.py:354` |
| Alerts list/detail/acknowledge | WORKING/PARTIAL | `services/serving/app/api/v1/endpoints/alerts.py` |
| Alerts stats endpoint | MOCK/STUB | `services/serving/app/api/v1/endpoints/alerts.py:126` |
| Fleets list/detail | WORKING | `services/serving/app/api/v1/endpoints/fleets.py` |
| Fleet summary/statistics | MOCK/STUB | `services/serving/app/api/v1/endpoints/fleets.py:80`, `:99` |
| Analytics overview/fuel/drivers/heatmap | MOCK/STUB | `services/serving/app/api/v1/endpoints/analytics.py` |
| Geospatial endpoints | MOCK/STUB/PARTIAL | `services/serving/app/domains/geospatial/repository.py`, `services/serving/app/api/v1/endpoints/geospatial.py:107` |
| Dispatch endpoints | MOCK/STUB | `services/serving/app/domains/dispatch/repository.py:540` |
| Redis Pub/Sub fanout | WORKING | `services/serving/app/services/realtime_service.py` |
| Fleet WebSocket route | PARTIAL (security/behavior issues) | `services/serving/app/api/v1/endpoints/websocket.py` |
| GraphQL query layer | PARTIAL | `services/serving/app/graphql/resolvers.py` |

### API Gateway

| Feature | Status | Evidence |
|---|---|---|
| Service health aggregation | WORKING | `services/api_gateway/app/main.py` |
| Generic serving proxy | PARTIAL | `services/api_gateway/app/main.py` |
| Ingestion proxy path mapping | PARTIAL/INCORRECT | `services/api_gateway/app/main.py:140`, `:148` |
| WebSocket passthrough | NOT IMPLEMENTED | `services/api_gateway/app/main.py` (no WS proxy route) |

### Frontend

| Feature | Status | Evidence |
|---|---|---|
| Login/logout + token store | WORKING | `services/frontend/src/context/AuthContext.jsx` |
| Dashboard KPIs | PARTIAL | `services/frontend/src/pages/DashboardPage.jsx` |
| Vehicles list/search | WORKING/PARTIAL | `services/frontend/src/pages/VehiclesPage.jsx` |
| Alerts list + acknowledge | WORKING/PARTIAL | `services/frontend/src/pages/AlertsPage.jsx` |
| Live monitor WebSocket | PARTIAL (debug-style) | `services/frontend/src/pages/LiveMonitorPage.jsx` |
| Analytics page | PARTIAL (raw + mock backing) | `services/frontend/src/pages/AnalyticsPage.jsx` |
| Fleets page | PARTIAL (field mismatch) | `services/frontend/src/pages/FleetsPage.jsx` |
| Dispatch/geospatial pages | PARTIAL (backing stubs) | `services/frontend/src/pages/DispatchPage.jsx`, `GeospatialPage.jsx` |

### Simulator

| Feature | Status | Evidence |
|---|---|---|
| 1000 vehicles default | WORKING | `scripts/vehicle_simulator/config.py` |
| 5-second interval default | WORKING | `scripts/vehicle_simulator/config.py` |
| UUID-compatible payload schema | WORKING | `scripts/vehicle_simulator/telemetry_generator.py` |
| Optional fixed fleet UUID | WORKING | `scripts/vehicle_simulator/config.py`, `scripts/simulate_vehicles.py` |
| Continuous stream behavior (staggered) | WORKING (by design) | `scripts/vehicle_simulator/orchestrator.py:108`, `:114`, `:160` |

---

## 3) Issue Register (Prioritized)

## P0 - Must fix first (correctness/security)

1. **ING-001: Ingestion root endpoint returns 500**
- Symptom: `GET /` can fail validation because `HealthResponse.dependencies` is required.
- Evidence: `services/ingestion/app/main.py:74`, `services/ingestion/app/models.py`.
- Impact: confuses health checks and operator confidence.
- Fix direction: add `dependencies` in root response or change response model for `/`.

2. **SRV-001: WebSocket endpoint has no auth enforcement**
- Symptom: anyone can open `/api/v1/ws/fleet/{fleet_id}/live` and subscribe/broadcast.
- Evidence: `services/serving/app/api/v1/endpoints/websocket.py` (no token check).
- Impact: tenant data leakage risk.
- Fix direction: enforce JWT on WebSocket handshake and tenant-fleet match.

3. **SRV-002: WebSocket echoes client payloads to all clients**
- Symptom: client `ping` messages are rebroadcast as `type=message`.
- Evidence: `services/serving/app/api/v1/endpoints/websocket.py:27-35`.
- Impact: noisy feed, possible abuse channel.
- Fix direction: server should be read-only stream or strictly validate allowed client commands.

4. **SRV-003: Rate limiting middleware is effectively disabled**
- Symptom: middleware receives `redis=None`.
- Evidence: `services/serving/app/main.py:111`, `:113`.
- Impact: no request throttling protection.
- Fix direction: inject real Redis client or remove middleware until properly wired.

5. **SRV-004: Alert list returns 500 for invalid pagination (e.g., limit>100)**
- Symptom: invalid `limit` can become internal error.
- Evidence: `services/serving/app/api/v1/endpoints/alerts.py:32`, `:40`, `:49`.
- Impact: poor API contract; client-facing instability.
- Fix direction: use `Query(..., le=100)` and avoid blanket `except` converting validation to 500.

6. **GW-001: API Gateway ingestion route mapping is incorrect**
- Symptom: gateway proxies `/api/v1/ingest/*` to ingestion `/api/v1/ingest/*`, but ingestion serves `/api/v1/telemetry`.
- Evidence: `services/api_gateway/app/main.py:140`, `:148` vs `services/ingestion/app/api/telemetry.py`.
- Impact: gateway path fails or diverges from direct service behavior.
- Fix direction: map gateway route to actual ingestion routes (or standardize contract).

## P1 - High-priority feature completeness

7. **SRV-005: Analytics endpoints are static placeholders**
- Evidence: `services/serving/app/api/v1/endpoints/analytics.py`.
- Impact: dashboard analytics not tied to live data.

8. **SRV-006: Fleet summary/statistics endpoints are static placeholders**
- Evidence: `services/serving/app/api/v1/endpoints/fleets.py:80`, `:99`.
- Impact: fleet pages show fake metrics.

9. **SRV-007: Vehicle statistics endpoint is static placeholder**
- Evidence: `services/serving/app/api/v1/endpoints/vehicles.py:354`.
- Impact: no trustworthy vehicle-level analytics.

10. **SRV-008: Alerts stats endpoint is static placeholder**
- Evidence: `services/serving/app/api/v1/endpoints/alerts.py:126`.
- Impact: cannot monitor alert trends accurately.

11. **SRV-009: Geospatial repository is stubbed**
- Evidence: `services/serving/app/domains/geospatial/repository.py` (returns empty/false).
- Impact: nearby/geofence/route features not functional.

12. **SRV-010: Geospatial route ignores requested vehicle_id**
- Evidence: `services/serving/app/api/v1/endpoints/geospatial.py:107` uses `UUID(int=0)`.
- Impact: route history cannot be correct.

13. **SRV-011: Dispatch repository is stubbed**
- Evidence: `services/serving/app/domains/dispatch/repository.py:540+`.
- Impact: assignment flow is non-persistent/non-operational.

14. **SRV-012: Layering mismatch (services mostly bypassed)**
- Symptom: endpoints directly call repositories; little domain service orchestration outside identity.
- Evidence: endpoint imports in `services/serving/app/api/v1/endpoints/*.py`.
- Impact: harder to enforce consistent business logic and caching rules.

15. **UI-001: Dashboard active alert KPI uses wrong field**
- Symptom: uses `acknowledged` while API/model expose `resolved`.
- Evidence: `services/frontend/src/pages/DashboardPage.jsx:37`; model `services/serving/app/domains/monitoring/models.py`.
- Impact: alert KPI incorrect.

16. **UI-002: Fleets page field mismatch with backend response**
- Symptom: expects `name/status` while API returns `fleet_name/is_active`.
- Evidence: `services/frontend/src/pages/FleetsPage.jsx:41`, `:53`, `:54`; model `services/serving/app/domains/fleet/models.py`.
- Impact: blank/misleading fleet details.

17. **UI-003: No token refresh flow on 401**
- Evidence: `services/frontend/src/lib/api.js`, `services/frontend/src/context/AuthContext.jsx`.
- Impact: app silently degrades after token expiry.

18. **UI-004: Live monitor is raw JSON feed, not operational dashboard**
- Evidence: `services/frontend/src/pages/LiveMonitorPage.jsx:88`.
- Impact: high cognitive load; not usable for monitoring at scale.

19. **UI-005: Analytics/geospatial pages still render raw JSON blocks**
- Evidence: `services/frontend/src/pages/AnalyticsPage.jsx:83`, `services/frontend/src/pages/GeospatialPage.jsx:146`.
- Impact: poor readability and decision support.

## P2 - UX/performance/maintainability

20. **UI-006: No periodic aggregate refresh strategy (5s dashboard cadence)**
- Current state: mostly one-time fetch on mount.
- Evidence: `services/frontend/src/pages/DashboardPage.jsx`, others.

21. **UI-007: No pagination controls for large datasets**
- Current state: fixed calls with `page=1&limit=100`.
- Evidence: `services/frontend/src/pages/VehiclesPage.jsx`, `AlertsPage.jsx`.

22. **UI-008: Minimal error surfacing and recovery**
- Current state: many `.catch(() => setX([]))` with silent failure.
- Impact: hidden operational issues.

23. **SIM-001: Global stream is continuous (staggered), not bursty every 5s**
- Evidence: per-vehicle loops + ramp-up in `scripts/vehicle_simulator/orchestrator.py:108`, `:114`, `:160`.
- Note: This is expected math for 1000 vehicles/5s (~200 msg/sec).

24. **SIM-002: `vehicle_count` can diverge from fleet count sum if only env is changed**
- Evidence: counts are independent fields in `scripts/vehicle_simulator/config.py`; only CLI `--vehicles` rebalances in `scripts/simulate_vehicles.py`.

25. **GW-002: Gateway does not handle websocket forwarding**
- Evidence: no WS proxy route in `services/api_gateway/app/main.py`.

26. **GW-003: Gateway response decoding assumes JSON**
- Evidence: `response.json()` use in proxies at `services/api_gateway/app/main.py:160`, `:186`.
- Impact: brittle for non-JSON upstream responses.

---

## 4) UI/UX Direction for Live Monitoring (Recommended V1)

Objective: show only high-signal, action-driving information every 5 seconds while still supporting deep drill-down.

### Monitoring layout

1. **Top KPI strip (refresh every 5s)**
- Active vehicles
- Offline vehicles (>30s no telemetry)
- Critical alerts (last 5m)
- Alerts/min
- Ingestion lag p95

2. **Live Alert Rail (streaming, newest first)**
- Critical + warning only by default
- Ack action inline
- Filters: severity, fleet, alert type

3. **Fleet Health Grid (5s aggregates)**
- one card per fleet: active/offline/alert count/fuel health

4. **Map (clustered)**
- show only alerting/offline or selected fleet vehicles

5. **Trend charts (1m bins, rolling window)**
- telemetry throughput
- alert rate by type
- offline count trend

6. **Debug drawer (optional)**
- raw JSON stream hidden by default for developer diagnostics.

### Serving contract needed for this UX

1. `GET /api/v1/monitoring/summary?window=5m`
2. `GET /api/v1/monitoring/fleets?window=5m`
3. `GET /api/v1/monitoring/trends?window=30m&bucket=1m`
4. WebSocket events:
- `telemetry.delta` (minimal fields only)
- `alert.created`
- `alert.resolved`
- `fleet.summary.updated` (every 5s)

---

## 5) Execution Plan (Do One-by-One + Verify)

## Phase A - Correctness/Security first

1. ING-001 fix `/` health response model.
2. SRV-001 + SRV-002 secure and harden WebSocket behavior.
3. SRV-003 properly enable serving rate limiter.
4. SRV-004 normalize pagination validation for alerts.
5. GW-001 correct gateway ingestion route mapping.

Acceptance for Phase A:
- No 500 on root health checks.
- WebSocket requires valid JWT and tenant match.
- Alerts invalid query gives 422, not 500.
- Gateway forwards telemetry successfully through intended path.

## Phase B - Real data instead of placeholders

6. Implement SRV-005/006/007/008 using repositories/queries.
7. Implement SRV-009/010 geospatial on PostGIS data.
8. Implement SRV-011 dispatch persistence and retrieval.
9. Refactor SRV-012 into actual service-layer orchestration where needed.

Acceptance for Phase B:
- No static numbers from analytics/fleet stats/vehicle stats/alert stats.
- Dispatch and geospatial produce data-backed results.

## Phase C - Monitoring-focused frontend

10. Fix UI-001 + UI-002 schema mismatches.
11. Add UI-003 token refresh/reauth flow.
12. Redesign live monitor per Section 4 (replace raw JSON default).
13. Add 5-second aggregate refresh and pagination controls.
14. Improve error UX (explicit retries/status banners).

Acceptance for Phase C:
- Operator can identify issues in <10s without reading raw payload.
- Dashboard updates every 5 seconds with stable aggregates.
- Session expiry handled gracefully.

## Phase D - Load behavior and ops hardening

15. Address SIM-002 config consistency.
16. Add load/perf validation scripts for 1000 vehicles / 5 sec.
17. Add gateway websocket strategy if gateway remains public entrypoint.

Acceptance for Phase D:
- Reproducible load test + clear SLO metrics documented.

---

## 6) Verification Checklist Template (Use for Each Item)

For every issue fixed, validate:

1. Unit/integration tests updated or added.
2. Manual curl/WebSocket check.
3. Frontend behavior check (if impacted).
4. Logs show expected status (no hidden 500/401 loops).
5. Documented in PR with before/after evidence.

---

## 7) Notes for Next Work Session

1. Start with Phase A only.
2. Keep each PR small and single-purpose.
3. After every merged item, run end-to-end smoke:
- telemetry -> ingestion queue -> worker -> TimescaleDB/Redis -> serving API/WS -> frontend.
