import { useEffect, useState } from "react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";

export default function FleetsPage() {
  const { token } = useAuth();
  const [fleets, setFleets] = useState([]);
  const [selectedFleetId, setSelectedFleetId] = useState("");
  const [detail, setDetail] = useState(null);
  const [summary, setSummary] = useState(null);
  const [stats, setStats] = useState(null);
  const [period, setPeriod] = useState("day");

  useEffect(() => {
    apiRequest("/api/v1/fleets", {}, token)
      .then((d) => {
        const items = d.items || [];
        setFleets(items);
        if (items.length && !selectedFleetId) {
          setSelectedFleetId(items[0].fleet_id);
        }
      })
      .catch(() => setFleets([]));
  }, [token, selectedFleetId]);

  useEffect(() => {
    if (!selectedFleetId) return;
    apiRequest(`/api/v1/fleets/${selectedFleetId}`, {}, token).then(setDetail).catch(() => setDetail(null));
    apiRequest(`/api/v1/fleets/${selectedFleetId}/summary`, {}, token).then(setSummary).catch(() => setSummary(null));
    apiRequest(`/api/v1/fleets/${selectedFleetId}/statistics?period=${period}`, {}, token).then(setStats).catch(() => setStats(null));
  }, [token, selectedFleetId, period]);

  return (
    <div className="stack">
      <div className="panel">
        <div className="panel-head">
          <h3>Fleets</h3>
          <select value={selectedFleetId} onChange={(e) => setSelectedFleetId(e.target.value)}>
            {fleets.map((f) => (
              <option key={f.fleet_id} value={f.fleet_id}>
                {f.fleet_name || f.fleet_id}
              </option>
            ))}
          </select>
        </div>
        <div className="muted">Total fleets available: {fleets.length}</div>
      </div>

      <div className="panel-grid">
        <div className="panel">
          <h3>Fleet Detail</h3>
          <KV label="Fleet ID" value={detail?.fleet_id} />
          <KV label="Name" value={detail?.fleet_name} />
          <KV label="Status" value={detail?.is_active ? "active" : "inactive"} />
          <KV label="Company" value={detail?.company_name} />
          <KV label="Created" value={detail?.created_at} />
        </div>
        <div className="panel">
          <h3>Fleet Summary</h3>
          <KV label="Total Vehicles" value={summary?.total_vehicles} />
          <KV label="Active Vehicles" value={summary?.active_vehicles} />
          <KV label="Vehicles In Motion" value={summary?.vehicles_in_motion} />
          <KV label="Average Fuel" value={summary?.avg_fuel_level} />
        </div>
      </div>

      <div className="panel">
        <div className="panel-head">
          <h3>Fleet Statistics</h3>
          <select value={period} onChange={(e) => setPeriod(e.target.value)}>
            <option value="day">Day</option>
            <option value="week">Week</option>
            <option value="month">Month</option>
          </select>
        </div>
        <div className="kv-grid">
          <KV label="Distance (km)" value={stats?.total_distance_km} />
          <KV label="Fuel Consumption" value={stats?.avg_fuel_consumption} />
          <KV label="Active Hours" value={stats?.total_active_hours} />
          <KV label="Average Speed" value={stats?.average_speed_kmh} />
          <KV label="Total Alerts" value={stats?.total_alerts} />
        </div>
      </div>
    </div>
  );
}

function KV({ label, value }) {
  return (
    <div className="kv">
      <span>{label}</span>
      <strong>{value ?? "-"}</strong>
    </div>
  );
}
