import { useEffect, useMemo, useState } from "react";
import { useAuth } from "../context/AuthContext";
import { apiRequest, graphqlRequest } from "../lib/api";

export default function AnalyticsPage() {
  const { token, user } = useAuth();
  const [overview, setOverview] = useState(null);
  const [fuel, setFuel] = useState(null);
  const [drivers, setDrivers] = useState(null);
  const [heatmap, setHeatmap] = useState([]);
  const [graph, setGraph] = useState([]);
  const [period, setPeriod] = useState("day");

  useEffect(() => {
    if (!user?.tenant_id) return;

    apiRequest(`/api/v1/analytics/fleet/${user.tenant_id}/overview?period=${period}`, {}, token)
      .then(setOverview)
      .catch(() => setOverview(null));
    apiRequest(`/api/v1/analytics/fleet/${user.tenant_id}/fuel?period=${period}`, {}, token)
      .then(setFuel)
      .catch(() => setFuel(null));
    apiRequest(`/api/v1/analytics/fleet/${user.tenant_id}/drivers?period=${period}`, {}, token)
      .then(setDrivers)
      .catch(() => setDrivers(null));
    apiRequest(`/api/v1/analytics/fleet/${user.tenant_id}/heatmap?period=${period}`, {}, token)
      .then((d) => setHeatmap(d.hotspots || []))
      .catch(() => setHeatmap([]));

    graphqlRequest(
      `query { alerts(page: 1, limit: 50) { id severity } }`,
      {},
      token
    )
      .then((d) => setGraph(d?.data?.alerts || []))
      .catch(() => setGraph([]));
  }, [token, user?.tenant_id, period]);

  const buckets = useMemo(() => {
    const m = { critical: 0, warning: 0, info: 0, other: 0 };
    for (const a of graph) {
      const s = (a.severity || "").toLowerCase();
      if (m[s] !== undefined) m[s] += 1;
      else m.other += 1;
    }
    return m;
  }, [graph]);

  return (
    <div className="panel">
      <div className="panel-head">
        <h3>Analytics</h3>
        <select value={period} onChange={(e) => setPeriod(e.target.value)}>
          <option value="day">Day</option>
          <option value="week">Week</option>
          <option value="month">Month</option>
        </select>
      </div>
      <div className="kv"><span>Total Distance</span><strong>{overview?.total_distance_km ?? "-"}</strong></div>
      <div className="kv"><span>Average Speed</span><strong>{overview?.avg_speed_kmh ?? "-"}</strong></div>
      <div className="kv"><span>Active Vehicles</span><strong>{overview?.active_vehicles ?? "-"}</strong></div>
      <div className="kv"><span>Fuel Efficiency (km/l)</span><strong>{overview?.fuel_efficiency_km_per_liter ?? "-"}</strong></div>

      <h4 style={{ marginTop: 18 }}>Fuel Analytics</h4>
      <div className="kv"><span>Total Fuel Consumed</span><strong>{fuel?.total_fuel_consumed ?? "-"}</strong></div>
      <div className="kv"><span>Avg Fuel per Vehicle</span><strong>{fuel?.avg_fuel_per_vehicle ?? "-"}</strong></div>
      <div className="kv"><span>Efficiency Trend</span><strong>{fuel?.efficiency_trend ?? "-"}</strong></div>

      <h4 style={{ marginTop: 18 }}>Driver Analytics</h4>
      <div className="kv"><span>Total Drivers</span><strong>{drivers?.total_drivers ?? "-"}</strong></div>
      <div className="kv"><span>Avg Rating</span><strong>{drivers?.avg_rating ?? "-"}</strong></div>
      <div className="kv"><span>Safe Drivers</span><strong>{drivers?.safe_driving_drivers ?? "-"}</strong></div>
      <div className="kv"><span>Speeding Violations</span><strong>{drivers?.speeding_violations ?? "-"}</strong></div>

      <h4 style={{ marginTop: 18 }}>Alert Severity Breakdown (GraphQL)</h4>
      <Bar label="Critical" value={buckets.critical} color="#dc2626" />
      <Bar label="Warning" value={buckets.warning} color="#f59e0b" />
      <Bar label="Info" value={buckets.info} color="#0ea5e9" />
      <Bar label="Other" value={buckets.other} color="#64748b" />

      <h4 style={{ marginTop: 18 }}>Heatmap Hotspots</h4>
      <table className="table">
        <thead>
          <tr>
            <th>Latitude</th>
            <th>Longitude</th>
            <th>Intensity</th>
          </tr>
        </thead>
        <tbody>
          {heatmap.slice(0, 10).map((p, idx) => (
            <tr key={`${p.latitude}-${p.longitude}-${idx}`}>
              <td>{p.latitude}</td>
              <td>{p.longitude}</td>
              <td>{p.intensity}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Bar({ label, value, color }) {
  const width = Math.min(100, value * 12);
  return (
    <div className="bar-row">
      <div className="bar-label">{label}</div>
      <div className="bar-track">
        <div className="bar-fill" style={{ width: `${width}%`, backgroundColor: color }} />
      </div>
      <div className="bar-value">{value}</div>
    </div>
  );
}
