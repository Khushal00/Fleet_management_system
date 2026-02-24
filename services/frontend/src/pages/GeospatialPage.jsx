import { useEffect, useMemo, useState } from "react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";

function defaultRange() {
  const now = new Date();
  const start = new Date(now.getTime() - 2 * 60 * 60 * 1000);
  const fmt = (d) => d.toISOString().slice(0, 19);
  return { from: fmt(start), to: fmt(now) };
}

export default function GeospatialPage() {
  const { token } = useAuth();
  const [lat, setLat] = useState("28.6139");
  const [lng, setLng] = useState("77.2090");
  const [radius, setRadius] = useState("5");
  const [vehicleId, setVehicleId] = useState("");
  const range = useMemo(() => defaultRange(), []);
  const [from, setFrom] = useState(range.from);
  const [to, setTo] = useState(range.to);
  const [nearby, setNearby] = useState([]);
  const [knownVehicles, setKnownVehicles] = useState([]);
  const [geofences, setGeofences] = useState([]);
  const [geofenceResult, setGeofenceResult] = useState(null);
  const [route, setRoute] = useState([]);
  const [message, setMessage] = useState("");

  useEffect(() => {
    if (!token) return;
    const load = async () => {
      try {
        const [vehiclesResp, geofencesResp] = await Promise.all([
          apiRequest("/api/v1/vehicles?page=1&limit=100&include_unregistered=true&exclude_demo_seed=true", {}, token),
          apiRequest("/api/v1/geospatial/geofences", {}, token),
        ]);
        const vehicles = vehiclesResp?.items || [];
        setKnownVehicles(vehicles);
        if (!vehicleId && vehicles.length > 0) setVehicleId(vehicles[0].vehicle_id);
        setGeofences(geofencesResp?.items || []);
      } catch {
        setKnownVehicles([]);
        setGeofences([]);
      }
    };
    load();
  }, [token]);

  const findNearby = async () => {
    setMessage("");
    try {
      const d = await apiRequest(
        `/api/v1/geospatial/nearby?latitude=${Number(lat)}&longitude=${Number(lng)}&radius_km=${Number(radius)}`,
        {},
        token
      );
      setNearby(d.vehicles || []);
    } catch (e) {
      setMessage(e.message || "Unable to fetch nearby vehicles");
    }
  };

  const checkGeofence = async () => {
    setMessage("");
    try {
      const d = await apiRequest(
        "/api/v1/geospatial/geofence/check",
        {
          method: "POST",
          body: JSON.stringify({
            vehicle_id: vehicleId || undefined,
            center_latitude: Number(lat),
            center_longitude: Number(lng),
            radius_km: Number(radius),
          }),
        },
        token
      );
      setGeofenceResult(d);
    } catch (e) {
      setMessage(e.message || "Unable to check geofence");
    }
  };

  const fetchRoute = async () => {
    setMessage("");
    try {
      if (!vehicleId) {
        setMessage("Select a vehicle first");
        return;
      }
      const d = await apiRequest(
        `/api/v1/geospatial/route?vehicle_id=${encodeURIComponent(vehicleId)}&start_date=${encodeURIComponent(
          from
        )}&end_date=${encodeURIComponent(to)}`,
        {},
        token
      );
      setRoute(d.route || []);
    } catch (e) {
      setMessage(e.message || "Unable to load route");
    }
  };

  return (
    <div className="stack">
      <div className="panel">
        <h3>Geospatial Tools</h3>
        <div className="form-grid">
          <label>
            Latitude
            <input value={lat} onChange={(e) => setLat(e.target.value)} />
          </label>
          <label>
            Longitude
            <input value={lng} onChange={(e) => setLng(e.target.value)} />
          </label>
          <label>
            Radius (km)
            <input value={radius} onChange={(e) => setRadius(e.target.value)} />
          </label>
          <label>
            Vehicle ID
            <select value={vehicleId} onChange={(e) => setVehicleId(e.target.value)}>
              {knownVehicles.length === 0 ? <option value="">No vehicles loaded</option> : null}
              {knownVehicles.map((v) => (
                <option key={v.vehicle_id} value={v.vehicle_id}>
                  {(v.registration_number || "Unregistered")} - {v.vehicle_id}
                </option>
              ))}
            </select>
          </label>
          <label>
            Route Start (ISO)
            <input value={from} onChange={(e) => setFrom(e.target.value)} />
          </label>
          <label>
            Route End (ISO)
            <input value={to} onChange={(e) => setTo(e.target.value)} />
          </label>
        </div>
        <div className="row-actions">
          <button className="btn btn-primary" onClick={findNearby}>
            Find Nearby
          </button>
          <button className="btn btn-secondary" onClick={checkGeofence}>
            Check Geofence
          </button>
          <button className="btn btn-secondary" onClick={fetchRoute}>
            Get Route
          </button>
        </div>
        {message ? <div className="muted">{message}</div> : null}
      </div>

      <div className="panel-grid">
        <div className="panel">
          <h3>Nearby Vehicles</h3>
          <table className="table">
            <thead>
              <tr>
                <th>Vehicle</th>
                <th>Distance (km)</th>
              </tr>
            </thead>
            <tbody>
              {nearby.map((v, idx) => (
                <tr key={v.vehicle_id || idx}>
                  <td>{v.vehicle_id || "-"}</td>
                  <td>{v.distance_km ?? "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="panel">
          <h3>Geofence Status</h3>
          <KV label="Vehicle" value={geofenceResult?.vehicle_id} />
          <KV label="Inside Geofence" value={String(geofenceResult?.inside_geofence ?? "-")} />
          <KV label="Radius (km)" value={geofenceResult?.geofence?.radius_km} />
        </div>
      </div>

      <div className="panel">
        <h3>Route Points</h3>
        <table className="table">
          <thead>
            <tr>
              <th>Timestamp</th>
              <th>Latitude</th>
              <th>Longitude</th>
              <th>Speed</th>
            </tr>
          </thead>
          <tbody>
            {route.slice(0, 200).map((p, idx) => (
              <tr key={`${p.timestamp}-${idx}`}>
                <td>{p.timestamp || "-"}</td>
                <td>{p.latitude ?? "-"}</td>
                <td>{p.longitude ?? "-"}</td>
                <td>{p.speed_kmh ?? "-"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="panel">
        <h3>Geofences</h3>
        <table className="table">
          <thead>
            <tr>
              <th>Name</th>
              <th>Center</th>
              <th>Radius (km)</th>
              <th>Telemetry Points (24h)</th>
            </tr>
          </thead>
          <tbody>
            {geofences.map((g) => (
              <tr key={g.geofence_id}>
                <td>{g.name}</td>
                <td>{g.center?.latitude}, {g.center?.longitude}</td>
                <td>{g.radius_km}</td>
                <td>{g.points_count_24h}</td>
              </tr>
            ))}
            {geofences.length === 0 ? (
              <tr>
                <td colSpan={4}>No geofences available yet.</td>
              </tr>
            ) : null}
          </tbody>
        </table>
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
