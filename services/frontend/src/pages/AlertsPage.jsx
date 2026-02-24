import { useEffect, useState } from "react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";

const HIGH_PRIORITY_AGE_MINUTES = 15;

function formatAge(ts) {
  const then = new Date(ts).getTime();
  if (!Number.isFinite(then)) return "-";
  const diffMs = Math.max(0, Date.now() - then);
  const mins = Math.floor(diffMs / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m`;
  const hours = Math.floor(mins / 60);
  const remMins = mins % 60;
  return `${hours}h ${remMins}m`;
}

function alertStartedAt(alert) {
  return alert.created_at || alert.timestamp;
}

export default function AlertsPage() {
  const { token } = useAuth();
  const [queueData, setQueueData] = useState(null);
  const [loading, setLoading] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const data = await apiRequest(
        `/api/v1/alerts/queue?high_priority_age_minutes=${HIGH_PRIORITY_AGE_MINUTES}&limit=100`,
        {},
        token
      );
      setQueueData(data || null);
    } catch {
      setQueueData(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!token) return;
    load();
    const t = setInterval(load, 5000);
    return () => clearInterval(t);
  }, [token]);

  const resolveAlert = async (id) => {
    try {
      await apiRequest(`/api/v1/alerts/${id}/acknowledge`, { method: "POST", body: JSON.stringify({}) }, token);
      load();
    } catch {
      // ignore for demo
    }
  };

  const highPriority = queueData?.high_priority || [];
  const criticalOpen = queueData?.open_critical || [];
  const warningOpen = queueData?.open_warning || [];
  const infoOpen = queueData?.open_info || [];
  const recentResolved = queueData?.recently_resolved || [];
  const counts = queueData?.counts || {};

  const renderAlertRows = (items, section, totalCount = null) => (
    <div className="panel" style={{ marginBottom: 12 }}>
      <div className="panel-head">
        <h3>{section}</h3>
        <span className="chip chip-warn">{totalCount ?? items.length}</span>
      </div>
      <table className="table">
        <thead>
          <tr>
            <th>Severity</th>
            <th>Type</th>
            <th>Vehicle</th>
            <th>Age</th>
            <th>Message</th>
            <th>Action</th>
          </tr>
        </thead>
        <tbody>
          {items.map((a) => (
            <tr key={a.id}>
              <td>
                <span className={`chip ${String(a.severity || "").toLowerCase() === "critical" ? "chip-bad" : "chip-warn"}`}>
                  {a.severity || "-"}
                </span>
              </td>
              <td>{a.alert_type || "-"}</td>
              <td>{a.vehicle_id || "-"}</td>
              <td>{formatAge(alertStartedAt(a))}</td>
              <td>{a.message || "-"}</td>
              <td>
                <button className="btn btn-secondary" onClick={() => resolveAlert(a.id)}>
                  Resolve
                </button>
              </td>
            </tr>
          ))}
          {items.length === 0 ? (
            <tr>
              <td colSpan={6} className="muted">No alerts in this section</td>
            </tr>
          ) : null}
        </tbody>
      </table>
    </div>
  );

  return (
    <div className="panel">
      <div className="panel-head">
        <h3>Alerts - Operations Queue</h3>
        <div className="muted">
          {loading
            ? "Refreshing..."
            : `Open: ${counts.open_total || 0} | High Priority: ${counts.high_priority_total || 0} | SLA: ${HIGH_PRIORITY_AGE_MINUTES}m`}
        </div>
      </div>

      {renderAlertRows(
        highPriority,
        `High Priority (Critical unresolved > ${HIGH_PRIORITY_AGE_MINUTES}m)`,
        counts.high_priority_total
      )}
      {renderAlertRows(criticalOpen, "Open Critical", counts.open_critical_total)}
      {renderAlertRows(warningOpen, "Open Warning", counts.open_warning_total)}
      {renderAlertRows(infoOpen, "Open Info", counts.open_info_total)}

      <div className="panel">
        <div className="panel-head">
          <h3>Recently Resolved</h3>
          <span className="chip chip-ok">{recentResolved.length}</span>
        </div>
        <table className="table">
          <thead>
            <tr>
              <th>Severity</th>
              <th>Type</th>
              <th>Vehicle</th>
              <th>Resolved At</th>
            </tr>
          </thead>
          <tbody>
            {recentResolved.map((a) => (
              <tr key={a.id}>
                <td>{a.severity || "-"}</td>
                <td>{a.alert_type || "-"}</td>
                <td>{a.vehicle_id || "-"}</td>
                <td>{a.resolved_at ? new Date(a.resolved_at).toLocaleString() : "-"}</td>
              </tr>
            ))}
            {recentResolved.length === 0 ? (
              <tr>
                <td colSpan={4} className="muted">No resolved alerts yet</td>
              </tr>
            ) : null}
          </tbody>
        </table>
      </div>
    </div>
  );
}
