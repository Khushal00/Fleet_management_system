#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if ! command -v docker >/dev/null 2>&1; then
  echo "docker is required"
  exit 1
fi

if ! command -v curl >/dev/null 2>&1; then
  echo "curl is required"
  exit 1
fi

PYTHON_BIN="${PYTHON_BIN:-python3}"
if [[ -x "$ROOT_DIR/project_venv/bin/python" ]]; then
  PYTHON_BIN="$ROOT_DIR/project_venv/bin/python"
fi

if ! "$PYTHON_BIN" -c "import websockets" >/dev/null 2>&1; then
  echo "python websockets package is required"
  exit 1
fi

VEHICLE_ID="$("$PYTHON_BIN" - <<'PY'
import uuid
print(uuid.uuid4())
PY
)"

WS_LOG="/tmp/fleet_ws_smoke_${VEHICLE_ID}.log"
DB_WAIT_SECONDS="${DB_WAIT_SECONDS:-180}"
REDIS_WAIT_SECONDS="${REDIS_WAIT_SECONDS:-180}"
WS_WAIT_LOOPS="${WS_WAIT_LOOPS:-90}"

# Obtain auth token + tenant for websocket auth check.
LOGIN_EMAIL="${SMOKE_EMAIL:-manager@fleet1.com}"
LOGIN_PASSWORD="${SMOKE_PASSWORD:-TestPass123!}"
LOGIN_RESP="$(curl -fsS -X POST "http://127.0.0.1:8002/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d "{\"email\":\"${LOGIN_EMAIL}\",\"password\":\"${LOGIN_PASSWORD}\"}" || true)"

if [[ -z "$LOGIN_RESP" ]]; then
  echo "serving auth login failed"
  exit 1
fi

TOKEN="$(LOGIN_RESP="$LOGIN_RESP" "$PYTHON_BIN" - <<'PY'
import json
import os
try:
    data=json.loads(os.environ.get("LOGIN_RESP",""))
    print(data.get("access_token",""))
except Exception:
    print("")
PY
)"

FLEET_ID="$(LOGIN_RESP="$LOGIN_RESP" "$PYTHON_BIN" - <<'PY'
import json
import os
try:
    data=json.loads(os.environ.get("LOGIN_RESP",""))
    user=data.get("user",{}) or {}
    print(user.get("tenant_id",""))
except Exception:
    print("")
PY
)"

if [[ -z "$TOKEN" || -z "$FLEET_ID" ]]; then
  echo "could not extract token/tenant from login response"
  echo "$LOGIN_RESP"
  exit 1
fi

echo "Waiting for ingestion and serving health..."
for _ in $(seq 1 40); do
  if curl -fsS "http://127.0.0.1:8001/health" >/dev/null 2>&1 && curl -fsS "http://127.0.0.1:8002/health" >/dev/null 2>&1; then
    break
  fi
  sleep 2
done

if ! curl -fsS "http://127.0.0.1:8001/health" >/dev/null 2>&1; then
  echo "ingestion health check failed"
  exit 1
fi

if ! curl -fsS "http://127.0.0.1:8002/health" >/dev/null 2>&1; then
  echo "serving health check failed"
  exit 1
fi

echo "Starting websocket listener for fleet: $FLEET_ID"
"$PYTHON_BIN" - <<PY > "$WS_LOG" 2>&1 &
import asyncio
import websockets

WS_URL = "ws://127.0.0.1:8002/api/v1/ws/fleet/${FLEET_ID}/live?token=${TOKEN}"

async def main():
    async with websockets.connect(WS_URL, open_timeout=5) as ws:
        print(await asyncio.wait_for(ws.recv(), timeout=5))
        saw_realtime = False
        for _ in range(${WS_WAIT_LOOPS}):
            msg = await asyncio.wait_for(ws.recv(), timeout=2)
            print(msg)
            if '"type":"realtime"' in msg:
                saw_realtime = True
            if "${VEHICLE_ID}" in msg and '"type":"realtime"' in msg:
                return
        if saw_realtime:
            return
        raise RuntimeError("realtime message not received")

asyncio.run(main())
PY
WS_PID=$!

sleep 1

echo "Posting telemetry to ingestion for vehicle: $VEHICLE_ID"
curl -fsS -X POST "http://127.0.0.1:8001/api/v1/telemetry" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: fleet_delhi_jaipur_key" \
  -d "{
    \"timestamp\": \"$(date -u +%Y-%m-%dT%H:%M:%SZ)\",
    \"vehicle_id\": \"${VEHICLE_ID}\",
    \"fleet_id\": \"${FLEET_ID}\",
    \"location\": {\"latitude\": 28.6139, \"longitude\": 77.2090},
    \"vehicle_state\": {
      \"speed_kmh\": 66.6,
      \"fuel_pct\": 73.5,
      \"engine_temp_celsius\": 88.2,
      \"battery_voltage\": 12.5,
      \"odometer_km\": 12345.6,
      \"is_moving\": true,
      \"engine_on\": true
    }
  }" >/dev/null

echo "Waiting for TimescaleDB row (up to ${DB_WAIT_SECONDS}s)..."
for _ in $(seq 1 "${DB_WAIT_SECONDS}"); do
  COUNT="$(docker exec fleet_timescaledb psql -U fleet_user -d fleet_monitor -tAc "SELECT COUNT(*) FROM vehicle_telemetry WHERE vehicle_id='${VEHICLE_ID}';" | tr -d '[:space:]')"
  if [[ "$COUNT" != "0" && -n "$COUNT" ]]; then
    echo "DB check passed"
    break
  fi
  sleep 1
done

if [[ "${COUNT:-0}" == "0" || -z "${COUNT:-}" ]]; then
  echo "DB check failed"
  cat "$WS_LOG" || true
  exit 1
fi

echo "Waiting for Redis state key (up to ${REDIS_WAIT_SECONDS}s)..."
for _ in $(seq 1 "${REDIS_WAIT_SECONDS}"); do
  REDIS_VAL="$(docker exec fleet_redis redis-cli HGET "vehicle:${VEHICLE_ID}:state" fleet_id | tr -d '\r')"
  if [[ "$REDIS_VAL" == "$FLEET_ID" ]]; then
    echo "Redis check passed"
    break
  fi
  sleep 1
done

if [[ "${REDIS_VAL:-}" != "$FLEET_ID" ]]; then
  echo "Redis check failed"
  cat "$WS_LOG" || true
  exit 1
fi

echo "Waiting for websocket realtime message..."
if ! wait "$WS_PID"; then
  echo "WebSocket check failed"
  cat "$WS_LOG" || true
  exit 1
fi

echo "WebSocket check passed"
echo "Smoke test passed: ingestion -> DB/Redis -> serving websocket"
