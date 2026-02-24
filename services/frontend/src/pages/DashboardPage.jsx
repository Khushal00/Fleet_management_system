import { useEffect, useMemo, useRef, useState } from "react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";

export default function DashboardPage() {
  const { token, user } = useAuth();
  const [summary, setSummary] = useState(null);
  const [alertStats, setAlertStats] = useState(null);
  const [health, setHealth] = useState(null);
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const hasLoadedRef = useRef(false);

  useEffect(() => {
    if (!user?.tenant_id) return;

    const run = async () => {
      if (!hasLoadedRef.current) setLoading(true);
      else setRefreshing(true);
      const [s, a, h, o] = await Promise.all([
        apiRequest(`/api/v1/fleets/${user.tenant_id}/summary`, {}, token),
        apiRequest("/api/v1/alerts/stats?period=day", {}, token),
        apiRequest("/health"),
        apiRequest(`/api/v1/analytics/fleet/${user.tenant_id}/overview?period=day`, {}, token),
      ]);
      setSummary(s || null);
      setAlertStats(a || null);
      setHealth(h);
      setAnalytics(o || null);
      hasLoadedRef.current = true;
      setLoading(false);
      setRefreshing(false);
    };

    run().catch(() => {
      setLoading(false);
      setRefreshing(false);
    });
    const interval = setInterval(() => {
      run().catch(() => {});
    }, 5000);
    return () => clearInterval(interval);
  }, [token, user?.tenant_id]);

  const totalVehicles = useMemo(() => summary?.total_vehicles ?? null, [summary]);
  const activeVehicles = useMemo(() => summary?.active_vehicles ?? null, [summary]);
  const activeAlerts = useMemo(() => alertStats?.active_alerts ?? null, [alertStats]);
  const avgFuel = useMemo(() => {
    const val = summary?.avg_fuel_level;
    if (typeof val !== "number") return null;
    return `${Math.round(val)}%`;
  }, [summary]);

  const showValue = (value, fallback = "0") => {
    if (value === null || value === undefined) {
      return loading ? <span className="skeleton-text">Loading</span> : fallback;
    }
    return value;
  };

  return (
    <div>
      <div className="muted" style={{ marginBottom: 8 }}>{refreshing ? "Refreshing..." : "Live refresh every 5s"}</div>
      <section className="kpi-grid">
        <Kpi title="Total Vehicles" value={showValue(totalVehicles)} />
        <Kpi title="Active Vehicles" value={showValue(activeVehicles)} />
        <Kpi title="Active Alerts" value={showValue(activeAlerts)} />
        <Kpi title="Avg Fuel" value={showValue(avgFuel)} />
      </section>

      <section className="panel-grid">
        <article className="panel">
          <h3>System Health</h3>
          <div className="kv"><span>Status</span><strong>{showValue(health?.status, "unknown")}</strong></div>
          <div className="kv"><span>Database</span><strong>{showValue(health?.components?.database?.status, "unknown")}</strong></div>
          <div className="kv"><span>Redis</span><strong>{showValue(health?.components?.redis?.status, "unknown")}</strong></div>
        </article>

        <article className="panel">
          <h3>Fleet Overview</h3>
          <div className="kv"><span>Distance (km)</span><strong>{showValue(analytics?.total_distance_km)}</strong></div>
          <div className="kv"><span>Avg Speed</span><strong>{showValue(analytics?.avg_speed_kmh)}</strong></div>
          <div className="kv"><span>Active Hours</span><strong>{showValue(analytics?.total_active_hours)}</strong></div>
          <div className="kv"><span>Vehicles in Motion</span><strong>{showValue(summary?.vehicles_in_motion)}</strong></div>
        </article>
      </section>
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
