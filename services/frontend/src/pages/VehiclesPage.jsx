import { useEffect, useMemo, useState } from "react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";

function shortId(v) {
  const s = String(v || "");
  if (s.length <= 12) return s;
  return `${s.slice(0, 8)}...${s.slice(-4)}`;
}

function HoverId({ value }) {
  if (!value) return <span>-</span>;
  return (
    <span className="id-short" data-tooltip={value}>
      {shortId(value)}
    </span>
  );
}

export default function VehiclesPage() {
  const { token } = useAuth();
  const [vehicles, setVehicles] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pages, setPages] = useState(1);
  const [loading, setLoading] = useState(false);
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    const run = async () => {
      setLoading(true);
      try {
        const params = new URLSearchParams({
          page: String(page),
          limit: "50",
          include_unregistered: "true",
          exclude_demo_seed: "true",
        });
        if (q.trim()) params.set("search", q.trim());
        if (status) params.set("status", status);
        const data = await apiRequest(`/api/v1/vehicles?${params.toString()}`, { signal: controller.signal }, token);
        setVehicles(data.items || []);
        setTotal(data.total || 0);
        setPages(data.pages || 1);
      } catch {
        setVehicles([]);
        setTotal(0);
        setPages(1);
      } finally {
        setLoading(false);
      }
    };
    run();
    return () => controller.abort();
  }, [token, page, q, status]);

  useEffect(() => {
    setPage(1);
  }, [q, status]);

  const showingText = useMemo(() => {
    if (!total) return "No vehicles";
    const start = (page - 1) * 50 + 1;
    const end = Math.min(page * 50, total);
    return `Showing ${start}-${end} of ${total}`;
  }, [page, total]);

  return (
    <div className="panel">
      <div className="panel-head">
        <h3>Vehicles</h3>
        <div style={{ display: "flex", gap: 8 }}>
          <input
            placeholder="Search by vehicle ID / reg / make / model"
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
          <select value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">All status</option>
            <option value="active">active</option>
            <option value="inactive">inactive</option>
            <option value="maintenance">maintenance</option>
          </select>
        </div>
      </div>
      <p style={{ marginTop: 8, marginBottom: 12, opacity: 0.8 }}>{loading ? "Loading..." : showingText}</p>

      <table className="table">
        <thead>
          <tr>
            <th>Vehicle</th>
            <th>Registration</th>
            <th>Make/Model</th>
            <th>Status</th>
            <th>Fleet</th>
            <th>Last Speed</th>
          </tr>
        </thead>
        <tbody>
          {vehicles.map((v) => (
            <tr key={v.vehicle_id}>
              <td><HoverId value={v.vehicle_id} /></td>
              <td>{v.registration_number || v.vehicle_id}</td>
              <td>{[v.make, v.model].filter(Boolean).join(" ") || "-"}</td>
              <td><span className={`chip ${v.status === "active" ? "chip-ok" : "chip-warn"}`}>{v.status || "unknown"}</span></td>
              <td><HoverId value={v.fleet_id} /></td>
              <td>{typeof v?.current_state?.speed_kmh === "number" ? `${v.current_state.speed_kmh.toFixed(1)} km/h` : "-"}</td>
            </tr>
          ))}
          {!loading && vehicles.length === 0 && (
            <tr>
              <td colSpan={6}>No vehicles found for current filters.</td>
            </tr>
          )}
        </tbody>
      </table>
      <div style={{ marginTop: 12, display: "flex", gap: 8, alignItems: "center" }}>
        <button type="button" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>Prev</button>
        <span>Page {page} / {Math.max(pages, 1)}</span>
        <button type="button" disabled={page >= pages} onClick={() => setPage((p) => p + 1)}>Next</button>
      </div>
    </div>
  );
}
