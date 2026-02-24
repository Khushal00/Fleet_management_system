import { useEffect, useRef, useState } from "react";
import { useAuth } from "../context/AuthContext";
import { getApiBaseUrl } from "../lib/api";

function toWsUrl(httpBase, fleetId, token) {
  const u = new URL(httpBase);
  const proto = u.protocol === "https:" ? "wss:" : "ws:";
  const wsUrl = new URL(`${proto}//${u.host}/api/v1/ws/fleet/${fleetId}/live`);
  if (token) {
    wsUrl.searchParams.set("token", token);
  }
  return wsUrl.toString();
}

export default function LiveMonitorPage() {
  const { user, token } = useAuth();
  const [connected, setConnected] = useState(false);
  const [events, setEvents] = useState([]);
  const [vehicleSnapshots, setVehicleSnapshots] = useState([]);
  const [recentAlerts, setRecentAlerts] = useState([]);
  const [aggregate, setAggregate] = useState(null);
  const [trend, setTrend] = useState([]);
  const [showRaw, setShowRaw] = useState(false);
  const [lastStatus, setLastStatus] = useState("");
  const [wsUrl, setWsUrl] = useState("");
  const wsRef = useRef(null);
  const timerRef = useRef(null);
  const reconnectRef = useRef(null);
  const closedByUserRef = useRef(false);
  const telemetryReceiveTimesRef = useRef([]);

  useEffect(() => {
    if (!user?.tenant_id || !token) return;
    closedByUserRef.current = false;

    const connect = () => {
      const targetUrl = toWsUrl(getApiBaseUrl(), user.tenant_id, token);
      setWsUrl(targetUrl);
      const ws = new WebSocket(targetUrl);
      wsRef.current = ws;

      ws.onopen = () => {
        setConnected(true);
        setLastStatus("connected");
        if (timerRef.current) clearInterval(timerRef.current);
        timerRef.current = setInterval(() => {
          if (ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({ type: "ping", ts: new Date().toISOString() }));
          }
        }, 15000);
      };

      ws.onerror = () => {
        setConnected(false);
        setLastStatus("error");
      };
      ws.onclose = (e) => {
        setConnected(false);
        setLastStatus(`closed code=${e.code} reason=${e.reason || "none"}`);
        if (timerRef.current) clearInterval(timerRef.current);
        if (!closedByUserRef.current) {
          reconnectRef.current = setTimeout(connect, 2000);
        }
      };
      ws.onmessage = (ev) => {
        let parsed = ev.data;
        try {
          parsed = JSON.parse(ev.data);
        } catch {
          // keep raw payload
        }
        // Ignore client heartbeat echoes to keep monitor focused on backend events.
        if (
          parsed &&
          parsed.type === "message" &&
          parsed.payload &&
          parsed.payload.type === "ping"
        ) {
          return;
        }
        setEvents((prev) => [parsed, ...prev].slice(0, 80));
        if (parsed?.type === "aggregate") {
          setAggregate(parsed.metrics || null);
          setTrend((prev) => {
            const nextPoint = {
              ts: parsed.timestamp || new Date().toISOString(),
              throughput: parsed.metrics?.throughput_msg_per_sec || 0,
              openIncidents: parsed.metrics?.open_incidents || 0,
            };
            return [...prev.slice(-29), nextPoint];
          });
          return;
        }

        if (parsed?.type === "realtime" && parsed?.data?.type === "telemetry") {
          const nowMs = Date.now();
          telemetryReceiveTimesRef.current.push(nowMs);
          telemetryReceiveTimesRef.current = telemetryReceiveTimesRef.current.filter((ts) => nowMs - ts <= 60_000);

          setVehicleSnapshots((prev) => {
            const vehicleId = parsed.data.vehicle_id;
            const next = [{ ...parsed.data }, ...prev.filter((v) => v.vehicle_id !== vehicleId)];
            return next.slice(0, 20);
          });
        }
        if (parsed?.type === "realtime" && parsed?.data?.type === "alert") {
          setRecentAlerts((prev) => [{ ...parsed.data }, ...prev].slice(0, 25));
        }
      };
    };

    connect();
    return () => {
      closedByUserRef.current = true;
      if (reconnectRef.current) clearTimeout(reconnectRef.current);
      if (timerRef.current) clearInterval(timerRef.current);
      if (wsRef.current && wsRef.current.readyState <= WebSocket.OPEN) {
        wsRef.current.close();
      }
    };
  }, [token, user?.tenant_id]);

  const telemetryEventsLastMinute = telemetryReceiveTimesRef.current.length;
  const criticalAlerts = aggregate?.open_critical_incidents ?? recentAlerts.filter((a) => String(a.severity || "").toLowerCase() === "critical").length;
  const openIncidents = aggregate?.open_incidents ?? recentAlerts.length;
  const throughput = aggregate?.throughput_msg_per_sec ?? 0;
  const reporting5s = aggregate?.vehicles_reporting_5s ?? 0;
  const movingNow = aggregate?.vehicles_moving_now ?? 0;
  const trendMaxThroughput = Math.max(1, ...trend.map((p) => p.throughput || 0));

  return (
    <div className="panel">
      <div className="panel-head">
        <h3>Live Monitor</h3>
        <span className={`chip ${connected ? "chip-ok" : "chip-bad"}`}>{connected ? "Connected" : "Disconnected"}</span>
      </div>
      <section className="kpi-grid" style={{ marginBottom: 12 }}>
        <Kpi title="WS State" value={connected ? "Connected" : "Disconnected"} />
        <Kpi title="Telemetry / Min" value={telemetryEventsLastMinute} />
        <Kpi title="Throughput (msg/s)" value={throughput} />
        <Kpi title="Reporting (5s)" value={reporting5s} />
        <Kpi title="Moving Now" value={movingNow} />
        <Kpi title="Open Incidents" value={openIncidents} />
        <Kpi title="Critical Incidents" value={criticalAlerts} />
        <Kpi title="Vehicles (Snapshots)" value={vehicleSnapshots.length} />
      </section>

      <div className="muted" style={{ marginBottom: 8 }}>WS: {wsUrl || "not initialized"}</div>
      <div className="muted" style={{ marginBottom: 8 }}>State: {lastStatus || "connecting"}</div>
      <div className="panel" style={{ marginBottom: 12 }}>
        <h3>5s Throughput Trend (last 30 points)</h3>
        <div>
          {trend.map((p, idx) => (
            <div className="bar-row" key={`${p.ts}-${idx}`}>
              <span className="bar-label">{idx + 1}</span>
              <div className="bar-track">
                <div
                  className="bar-fill"
                  style={{
                    width: `${Math.max(1, (100 * (p.throughput || 0)) / trendMaxThroughput)}%`,
                    background: "#0f766e",
                  }}
                />
              </div>
              <span className="bar-value">{p.throughput}</span>
            </div>
          ))}
          {trend.length === 0 ? <div className="muted">Waiting for aggregate frames...</div> : null}
        </div>
      </div>

      <div className="panel-grid">
        <div className="panel">
          <h3>Latest Vehicle Signals</h3>
          <table className="table">
            <thead>
              <tr>
                <th>Vehicle</th>
                <th>Speed</th>
                <th>Fuel</th>
                <th>Engine Temp</th>
                <th>At</th>
              </tr>
            </thead>
            <tbody>
              {vehicleSnapshots.map((v) => (
                <tr key={v.vehicle_id}>
                  <td>{v.vehicle_id}</td>
                  <td>{v.vehicle_state?.speed_kmh ?? "-"}</td>
                  <td>{v.vehicle_state?.fuel_pct ?? "-"}</td>
                  <td>{v.vehicle_state?.engine_temp_celsius ?? "-"}</td>
                  <td>{v.timestamp || "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="panel">
          <h3>Latest Alerts</h3>
          <table className="table">
            <thead>
              <tr>
                <th>Action</th>
                <th>Severity</th>
                <th>Vehicle</th>
                <th>Type</th>
              </tr>
            </thead>
            <tbody>
              {recentAlerts.map((a, idx) => (
                <tr key={`${a.vehicle_id || "a"}-${idx}`}>
                  <td>{a.event_action || (a.resolved ? "resolved" : "opened")}</td>
                  <td>{a.severity || "-"}</td>
                  <td>{a.vehicle_id || "-"}</td>
                  <td>{a.alert_type || "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div style={{ marginTop: 12 }}>
        <button className="btn btn-secondary" onClick={() => setShowRaw((v) => !v)}>
          {showRaw ? "Hide Raw Events" : "Show Raw Events"}
        </button>
      </div>
      {showRaw ? (
        <div className="feed" style={{ marginTop: 8 }}>
          {events.map((e, i) => (
            <pre key={i}>{typeof e === "string" ? e : JSON.stringify(e, null, 2)}</pre>
          ))}
        </div>
      ) : null}
    </div>
  );
}

function Kpi({ title, value }) {
  return (
    <div className="kpi-card">
      <div className="kpi-title">{title}</div>
      <div className="kpi-value">{value}</div>
    </div>
  );
}
