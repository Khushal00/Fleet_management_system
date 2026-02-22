# 🧪 COMPLETE SYSTEM TEST - Step by Step

This document will test EVERYTHING that has been completed in the Fleet Monitor System.

---

## 📋 **What We're Testing**

### ✅ **Phase 1: Foundation (Serving Layer)**
- Database connections (TimescaleDB + PostGIS)
- Redis connections
- Database schema (all tables)
- Indexes and constraints

### ✅ **Phase 2: Data Access Layer (Serving Layer)**
- 8 Repositories (all CRUD operations)
- Multi-tenancy enforcement
- Geospatial queries (PostGIS)
- Pagination
- Caching (Redis)

### ✅ **Ingestion Service (Complete)**
- Telemetry ingestion API
- Background processing (ARQ workers)
- Alert generation
- Redis caching
- TimescaleDB writes

### ✅ **API Gateway**
- Request routing
- Rate limiting
- Health checks
- CORS

### ✅ **Bounded Context Refactoring**
- Domain structure
- Models moved
- Repositories moved
- Documentation

---

## 🚀 **STEP 1: Check Docker Services**

### Test: Are all services running?

```bash
docker ps
```

**Expected Output:**
```
CONTAINER ID   IMAGE                          STATUS         PORTS
xxxxx          timescale/timescaledb-ha:pg15  Up X minutes   0.0.0.0:5432->5432/tcp
xxxxx          redis:7-alpine                 Up X minutes   0.0.0.0:6379->6379/tcp
xxxxx          fleet_api_gateway              Up X minutes   0.0.0.0:8000->8000/tcp
xxxxx          fleet_ingestion                Up X minutes   0.0.0.0:8001->8001/tcp
xxxxx          fleet_serving                  Up X minutes   0.0.0.0:8002->8002/tcp
```

**✅ PASS:** All 5 containers running
**❌ FAIL:** Any container missing or unhealthy

---

## 🚀 **STEP 2: Test Database (TimescaleDB + PostGIS)**

### Test 2.1: Database Connection
```bash
docker exec -it fleet_timescaledb psql -U fleet_user -d fleet_monitor -c "SELECT 1 as connected;"
```

**Expected Output:**
```
 connected 
-----------
         1
```

### Test 2.2: Check Extensions
```bash
docker exec -it fleet_timescaledb psql -U fleet_user -d fleet_monitor -c "
SELECT name, default_version, installed_version 
FROM pg_available_extensions 
WHERE name IN ('timescaledb', 'postgis');
"
```

**Expected Output:**
```
    name     | default_version | installed_version 
-------------+-----------------+-------------------
 timescaledb | 2.x.x          | 2.x.x
 postgis     | 3.x.x          | 3.x.x
```

### Test 2.3: Check All Tables
```bash
docker exec -it fleet_timescaledb psql -U fleet_user -d fleet_monitor -c "\dt"
```

**Expected Output:**
```
                    List of relations
 Schema |         Name          | Type  |   Owner    
--------+-----------------------+-------+------------
 public | fleets                | table | fleet_user
 public | vehicles              | table | fleet_user
 public | drivers               | table | fleet_user
 public | vehicle_assignments   | table | fleet_user
 public | users                 | table | fleet_user
 public | refresh_tokens        | table | fleet_user
 public | vehicle_telemetry     | table | fleet_user (hypertable)
 public | vehicle_alerts        | table | fleet_user
```

**✅ PASS:** All 8 tables exist
**❌ FAIL:** Any table missing

---

## 🚀 **STEP 3: Test Redis**

### Test 3.1: Redis Connection
```bash
docker exec -it fleet_redis redis-cli PING
```

**Expected Output:**
```
PONG
```

### Test 3.2: Redis Write/Read
```bash
docker exec -it fleet_redis redis-cli SET test_key "test_value"
docker exec -it fleet_redis redis-cli GET test_key
```

**Expected Output:**
```
OK
"test_value"
```

---

## 🚀 **STEP 4: Test API Gateway**

### Test 4.1: Gateway Health Check
```bash
curl http://localhost:8000/health
```

**Expected Output:**
```json
{
  "status": "healthy",
  "service": "api-gateway",
  "timestamp": 1234567890.123
}
```

### Test 4.2: Services Health Check
```bash
curl http://localhost:8000/health/services
```

**Expected Output:**
```json
{
  "gateway": "healthy",
  "services": {
    "ingestion": "healthy",
    "serving": "healthy"
  },
  "timestamp": 1234567890.123
}
```

### Test 4.3: Rate Limiting
```bash
# Send 101 requests quickly (should get rate limited on 101st)
for i in {1..101}; do
  curl -s http://localhost:8000/health | grep -q "healthy" && echo "Request $i: OK" || echo "Request $i: RATE LIMITED"
done
```

**Expected Output:**
```
Request 1: OK
Request 2: OK
...
Request 100: OK
Request 101: RATE LIMITED
```

---

## 🚀 **STEP 5: Test Ingestion Service**

### Test 5.1: Ingestion Health Check
```bash
curl http://localhost:8001/health
```

**Expected Output:**
```json
{
  "status": "healthy",
  "service": "ingestion-service",
  "version": "1.0.0",
  "timestamp": "2026-02-22T..."
}
```

### Test 5.2: Send Telemetry (via Gateway)
```bash
curl -X POST http://localhost:8000/api/v1/ingest/telemetry \
  -H "Content-Type: application/json" \
  -H "X-API-Key: fleet_delhi_jaipur_key" \
  -d '{
    "vehicle_id": "TEST-TRUCK-001",
    "fleet_id": "550e8400-e29b-41d4-a716-446655440000",
    "timestamp": "2026-02-22T10:00:00Z",
    "latitude": 28.6139,
    "longitude": 77.2090,
    "speed_kmh": 65.5,
    "fuel_pct": 75.0,
    "engine_temp_c": 85.0,
    "odometer_km": 12345.6
  }'
```

**Expected Output:**
```json
{
  "status": "queued",
  "message": "Telemetry data queued for processing",
  "vehicle_id": "TEST-TRUCK-001"
}
```

### Test 5.3: Verify Telemetry in Database (wait 5 seconds)
```bash
sleep 5
docker exec -it fleet_timescaledb psql -U fleet_user -d fleet_monitor -c "
SELECT vehicle_id, latitude, longitude, speed_kmh, fuel_pct 
FROM vehicle_telemetry 
WHERE vehicle_id = 'TEST-TRUCK-001' 
ORDER BY timestamp DESC 
LIMIT 1;
"
```

**Expected Output:**
```
   vehicle_id    | latitude | longitude | speed_kmh | fuel_pct 
-----------------+----------+-----------+-----------+----------
 TEST-TRUCK-001  |  28.6139 |   77.2090 |      65.5 |     75.0
```

---

## 🚀 **STEP 6: Test Serving Service (Phase 2 Repositories)**

We'll run the verification script that tests all 8 repositories:

```bash
cd services/serving
source ../../project_venv/bin/activate
python scripts/verify_repositories.py
```

**Expected Output:**
```
🧪 Testing Fleet Monitor System - Phase 2 Repositories

✅ 1. FleetRepository
   ✅ create_fleet
   ✅ get_fleet
   ✅ list_fleets
   ✅ update_fleet
   ✅ get_fleet_summary

✅ 2. VehicleRepository
   ✅ create_vehicle
   ✅ get_vehicle
   ✅ list_vehicles
   ✅ update_vehicle
   ✅ get_vehicle_location
   ✅ find_vehicles_near_point (PostGIS)
   ✅ find_vehicles_in_polygon (PostGIS)

✅ 3. DriverRepository
   ✅ create_driver
   ✅ get_driver
   ✅ list_drivers
   ✅ update_driver
   ✅ get_available_drivers

✅ 4. AssignmentRepository
   ✅ create_assignment
   ✅ end_assignment
   ✅ get_active_assignment_for_vehicle
   ✅ get_assignment_history

✅ 5. TelemetryRepository (READ-ONLY)
   ✅ get_latest_telemetry
   ✅ get_vehicle_telemetry_history
   ✅ get_telemetry_aggregates (TimescaleDB time_bucket)

✅ 6. AlertRepository
   ✅ get_alert
   ✅ get_alerts
   ✅ acknowledge_alert
   ✅ get_unacknowledged_count (Redis cache)
   ✅ get_alert_statistics

✅ 7. UserRepository
   ✅ create_user
   ✅ authenticate_user
   ✅ get_user_permissions (RBAC)
   ✅ check_permission
   ✅ JWT token management

✅ 8. BaseRepository
   ✅ Pagination
   ✅ Multi-tenancy enforcement

🎉 ALL TESTS PASSED!
```

**✅ PASS:** All repository tests pass
**❌ FAIL:** Any test fails

---

## 🚀 **STEP 7: Test Bounded Context Refactoring**

### Test 7.1: Check Domain Structure
```bash
ls -la services/serving/app/domains/
```

**Expected Output:**
```
drwxr-xr-x  fleet/
drwxr-xr-x  dispatch/
drwxr-xr-x  telemetry/
drwxr-xr-x  monitoring/
drwxr-xr-x  identity/
drwxr-xr-x  analytics/
drwxr-xr-x  geospatial/
```

### Test 7.2: Check Domain Files
```bash
find services/serving/app/domains -name "*.py" -o -name "*.md" | sort
```

**Expected Output:**
```
services/serving/app/domains/__init__.py
services/serving/app/domains/analytics/__init__.py
services/serving/app/domains/analytics/README.md
services/serving/app/domains/dispatch/__init__.py
services/serving/app/domains/dispatch/models.py
services/serving/app/domains/dispatch/README.md
services/serving/app/domains/dispatch/repository.py
services/serving/app/domains/fleet/__init__.py
services/serving/app/domains/fleet/models.py
services/serving/app/domains/fleet/README.md
services/serving/app/domains/fleet/repository.py
services/serving/app/domains/geospatial/__init__.py
services/serving/app/domains/geospatial/README.md
services/serving/app/domains/identity/__init__.py
services/serving/app/domains/identity/models.py
services/serving/app/domains/identity/README.md
services/serving/app/domains/identity/repository.py
services/serving/app/domains/monitoring/__init__.py
services/serving/app/domains/monitoring/models.py
services/serving/app/domains/monitoring/README.md
services/serving/app/domains/monitoring/repository.py
services/serving/app/domains/telemetry/__init__.py
services/serving/app/domains/telemetry/models.py
services/serving/app/domains/telemetry/README.md
services/serving/app/domains/telemetry/repository.py
```

**✅ PASS:** All 21 files exist
**❌ FAIL:** Any file missing

---

## 📊 **FINAL SUMMARY**

After running all tests, you should have:

| Component | Status | Tests |
|-----------|--------|-------|
| **Docker Services** | ✅ | 5/5 containers running |
| **TimescaleDB** | ✅ | Connection, extensions, 8 tables |
| **PostGIS** | ✅ | Extension installed, geospatial queries work |
| **Redis** | ✅ | Connection, read/write |
| **API Gateway** | ✅ | Health checks, routing, rate limiting |
| **Ingestion Service** | ✅ | API, background workers, telemetry storage |
| **Serving Service** | ✅ | 8 repositories, all CRUD operations |
| **Bounded Contexts** | ✅ | 7 domains, 21 files |

---

## 🎯 **Next Steps After Testing**

If all tests pass:
1. ✅ Update import statements (old paths → new domain paths)
2. ✅ Remove old files (app/models/, app/repositories/)
3. ✅ Run tests again to ensure nothing broke
4. ✅ Start implementing Phase 3 (Service Layer)

If any tests fail:
1. ❌ Check error messages
2. ❌ Fix issues
3. ❌ Re-run tests
4. ❌ Don't proceed until all tests pass

