# Ingestion Layer Verification Guide

## 🎯 What We're Verifying

The ingestion layer should:
1. ✅ Accept HTTP POST requests with telemetry data
2. ✅ Validate API keys (return 401 if invalid)
3. ✅ Validate payload structure with Pydantic (return 422 if invalid)
4. ✅ Enqueue messages to ARQ queue in Redis
5. ✅ Return 202 Accepted immediately (not wait for processing)
6. ✅ Show queue depth growing as messages arrive

## 📋 Prerequisites

1. **Infrastructure Running**:
   ```bash
   docker-compose up -d
   ```
   This starts Redis and TimescaleDB.

2. **Virtual Environment Activated**:
   ```bash
   source ../../project_venv/bin/activate
   ```

## 🚀 Step-by-Step Verification

### Step 1: Start the Ingestion Service

Open Terminal 1:
```bash
cd services/ingestion
source ../../project_venv/bin/activate
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

**Expected Output**:
```
============================================================
🚀 Starting ingestion-service v1.0.0
============================================================
🔌 Connecting to TimescaleDB at localhost:5432...
✅ TimescaleDB connection pool created
🔌 Connecting to Redis at localhost:6379...
✅ Redis connection pool created
🔌 Connecting to ARQ queue at localhost:6379...
✅ ARQ queue connection pool created
✅ All connections established
📡 API listening on 0.0.0.0:8001
============================================================
INFO:     Uvicorn running on http://0.0.0.0:8001
```

### Step 2: Run Verification Script

Open Terminal 2:
```bash
cd services/ingestion
source ../../project_venv/bin/activate
python verify_ingestion.py
```

**Expected Output**:
```
============================================================
🚀 INGESTION LAYER VERIFICATION
============================================================

🏥 Testing Health Endpoint
============================================================
Status Code: 200
Response: {
  "status": "healthy",
  "service": "ingestion-service",
  "version": "1.0.0",
  "dependencies": {
    "redis": "connected",
    "timescaledb": "connected",
    "arq_queue": {
      "status": "connected",
      "queue_name": "telemetry_queue",
      "queued_jobs": 0,
      "in_progress_jobs": 0,
      "total_pending": 0
    }
  }
}

📤 Sending Test Telemetry (Vehicle: TEST_VEHICLE_001)
============================================================
Status Code: 202
Response: {
  "status": "accepted",
  "message": "Telemetry data queued for processing",
  "vehicle_id": "TEST_VEHICLE_001"
}
✅ Telemetry accepted!

📊 Checking Queue Depth
============================================================
Queue Name: telemetry_queue
Queued Jobs: 1
In Progress: 0
Total Pending: 1

✅ Queue has 1 messages waiting!

📋 VERIFICATION SUMMARY
============================================================
Health Check:     ✅ PASS
Telemetry Submit: ✅ PASS
Queue Enqueued:   ✅ PASS

🎉 Ingestion layer is working correctly!
```

### Step 3: Run Load Test

Test with multiple messages:
```bash
python load_test.py --vehicles 10 --messages 5
```

**Expected Output**:
```
============================================================
🚀 INGESTION LAYER LOAD TEST
============================================================
Vehicles: 10
Messages per vehicle: 5
Total messages: 50

📤 Sending 50 messages...

============================================================
📊 LOAD TEST RESULTS
============================================================
Total Messages:   50
Successful:       50 ✅
Failed:           0 ❌
Duration:         0.45 seconds
Throughput:       111.1 messages/second

🎉 All messages accepted successfully!
   Check the queue monitor to see them accumulating.
```

### Step 4: Monitor Queue in Real-Time

Open Terminal 3:
```bash
cd services/ingestion
source ../../project_venv/bin/activate
python monitor_queue.py
```

**Expected Output**:
```
======================================================================
📊 ARQ QUEUE MONITOR - Real-time Evidence of Ingestion
======================================================================
Queue Name: telemetry_queue
Update Interval: 2 seconds
Press Ctrl+C to stop
======================================================================

Time         Queued     In Progress  Total      Rate (msg/s)    Status
----------------------------------------------------------------------
10:30:00     0          0            0             0.0/s        ⚪ IDLE
10:30:02     51         0            51           25.5/s        🟢 ACTIVE
10:30:04     51         0            51            0.0/s        🟢 ACTIVE
```

### Step 5: Test with Vehicle Simulator

Now test with the actual vehicle simulator:

Terminal 4:
```bash
cd scripts/vehicle_simulator
source ../../project_venv/bin/activate
python main.py
```

Watch Terminal 3 (queue monitor) - you should see:
- Queue depth increasing rapidly
- Rate showing messages/second
- Status showing 🟢 ACTIVE

## 🔍 Evidence to Look For

### ✅ Success Indicators:

1. **Terminal 1 (Service Logs)**:
   ```
   📥 Enqueued telemetry from DL01AB1234 (fleet: delhi_jaipur) → Job ID: abc123...
   📥 Enqueued telemetry from DL02CD5678 (fleet: delhi_jaipur) → Job ID: def456...
   ```

2. **Terminal 3 (Queue Monitor)**:
   ```
   Time         Queued     In Progress  Total      Rate (msg/s)    Status
   10:30:00     0          0            0             0.0/s        ⚪ IDLE
   10:30:02     150        0            150          75.0/s        🟢 ACTIVE
   10:30:04     320        0            320          85.0/s        🟢 ACTIVE
   ```

3. **Health Endpoint** (http://localhost:8001/health):
   - Shows all dependencies connected
   - Shows queue depth growing

### ❌ Failure Indicators:

1. **401 Unauthorized**: Invalid API key
2. **422 Validation Error**: Invalid payload structure
3. **503 Service Unavailable**: Queue connection failed
4. **Queue depth not increasing**: Messages not being enqueued

## 🧪 Manual Testing with curl

Test authentication:
```bash
# Valid API key - should return 202
curl -X POST http://localhost:8001/api/v1/telemetry \
  -H "Content-Type: application/json" \
  -H "X-API-Key: fleet_delhi_jaipur_key" \
  -d '{
    "timestamp": "2024-01-15T10:30:00Z",
    "vehicle_id": "TEST_001",
    "fleet_id": "test_fleet",
    "location": {"latitude": 28.7041, "longitude": 77.1025},
    "vehicle_state": {
      "speed_kmh": 45.5,
      "fuel_pct": 75.0,
      "engine_temp_celsius": 85.0,
      "battery_voltage": 12.6,
      "odometer_km": 15000.0,
      "is_moving": true,
      "engine_on": true
    }
  }'

# Invalid API key - should return 401
curl -X POST http://localhost:8001/api/v1/telemetry \
  -H "Content-Type: application/json" \
  -H "X-API-Key: invalid_key" \
  -d '{"timestamp": "2024-01-15T10:30:00Z", ...}'
```

## 📊 What Success Looks Like

After running all verification steps, you should see:

1. ✅ Service starts without errors
2. ✅ Health check shows all dependencies connected
3. ✅ Test messages return 202 Accepted
4. ✅ Queue depth increases with each message
5. ✅ Load test shows high throughput (>100 msg/s)
6. ✅ Queue monitor shows messages accumulating
7. ✅ Invalid API keys are rejected with 401
8. ✅ Invalid payloads are rejected with 422

## 🎯 Next Steps

Once verification is complete:
- Messages are accumulating in the ARQ queue
- Ready to build the processing layer (ARQ workers)
- Workers will pull messages and write to TimescaleDB

